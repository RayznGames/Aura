
"""
Aura 2.0
backend/llm/model_runtime.py

Persistent llama.cpp runtime.

Responsibilities
----------------
• Own the llama.cpp model instance
• Load and unload GGUF models
• Configure CPU/GPU placement
• Configure memory mapping
• Configure context and batching
• Execute inference requests
• Stream generated tokens
• Maintain runtime statistics

This module contains no browser or MessageBus logic.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import llama_cpp
from llama_cpp import Llama

try:
    from llama_cpp.llama_chat_format import Gemma4ChatHandler
except ImportError:
    Gemma4ChatHandler = None

from backend.core import (
    ConfigurationManager,
    ModelLoadError,
    ModelNotLoaded,
)

from .generation_request import GenerationRequest
from .generation_response import (
    GenerationResponse,
    GenerationToken,
)
from .runtime_statistics import RuntimeStatistics


class ModelRuntime:
    """
    Persistent llama.cpp runtime.

    Owns exactly one Llama instance during its lifetime.
    """

    def __init__(self,configuration: ConfigurationManager) -> None:

        self._configuration = configuration
        self._statistics = RuntimeStatistics()
        self._model: Llama | None = None
        self._model_path: Path | None = None

    # ==================================================================
    # Lifecycle
    # ==================================================================

    def load(self) -> None:
        """
        Load the configured GGUF model.

        Loading is transactional:
        if construction fails, the previous runtime remains
        untouched.
        """

        if self.loaded:
            return

        path = self._resolve_model_path()
        settings = self._build_model_settings()

        try:
            chat_handler = self._build_multimodal_handler(path)

            if chat_handler is not None:
                settings["chat_handler"] = chat_handler

            model = Llama(
                model_path=str(path),
                **settings,
            )

        except Exception as exc:

            raise ModelLoadError(
                "Failed to load model.\n"
                f"Profile: "
                f"{self._configuration.active_profile}\n"
                f"Model: {path}\n"
                f"GPU layers: "
                f"{settings['n_gpu_layers']}\n"
                f"Context: "
                f"{settings['n_ctx']}\n"
                f"Reason: {exc}"
            ) from exc

        # --------------------------------------------------------------
        # Commit only after successful construction.
        # --------------------------------------------------------------

        self._model = model
        self._model_path = path
        self._statistics.model_loaded(path.name)

    # ------------------------------------------------------------------

    def unload(self) -> None:
        """
        Release the current llama.cpp model.

        Safe to call repeatedly.
        """

        model = self._model

        if model is None:
            return

        self._model = None
        self._model_path = None

        try:

            del model

        finally:

            self._statistics.model_unloaded()

    def reset(self) -> None:
        """
        Reset the llama.cpp KV cache/context state.

        This does not unload, reload, recreate, or otherwise modify
        the current model instance.
        """

        model = self._require_model()
        model.reset()
        
    # ==================================================================
    # Model Configuration
    # ==================================================================

    def _build_model_settings(self) -> dict:
        """
        Convert Aura configuration into Llama constructor arguments.
        """

        llm = self._configuration.model_section("runtime")

        return {
            # ----------------------------------------------------------
            # Model
            # ----------------------------------------------------------
            "n_gpu_layers":int(llm.get("gpu_layers",-1,)),
            # ----------------------------------------------------------
            # GPU distribution
            # ----------------------------------------------------------
            "split_mode":self._resolve_split_mode(llm.get("split_mode","layer")),

            "main_gpu":int(llm.get("main_gpu",0)),

            "tensor_split":llm.get("tensor_split"),
            # ----------------------------------------------------------
            # Model memory
            # ----------------------------------------------------------
            "use_mmap":bool(llm.get("use_mmap",True)),

            "use_mlock":bool(llm.get("use_mlock",False)),
            # ----------------------------------------------------------
            # Context
            # ----------------------------------------------------------
            "n_ctx":int(llm.get("context_length",32768)),

            "n_batch":int(llm.get("n_batch",512)),

            "n_ubatch":int(llm.get("n_ubatch",512,)),
            # ----------------------------------------------------------
            # CPU
            # ----------------------------------------------------------
            "n_threads":llm.get("n_threads"),

            "n_threads_batch":llm.get("n_threads_batch"),
            # ----------------------------------------------------------
            # Attention / KV
            # ----------------------------------------------------------

            "offload_kqv":bool(llm.get("offload_kqv",True)),

            "flash_attn":self._resolve_flash_attention(llm.get("flash_attention",False)),

            # ----------------------------------------------------------
            # KV cache
            # ----------------------------------------------------------

            #"type_k":self._resolve_cache_type(llm.get("cache_type_k","q8_0")),

            #"type_v":self._resolve_cache_type(llm.get("cache_type_v","q8_0")),

            # ----------------------------------------------------------
            # Reproducibility
            # ----------------------------------------------------------
            "seed":int(llm.get("seed",-1)),
        }

    # ==================================================================
    # Configuration Helpers
    # ==================================================================

    @staticmethod
    def _resolve_split_mode(
        value: str | int,
    ) -> int:
        """
        Convert Aura's readable split-mode name into llama.cpp's
        numeric constant.
        """

        if isinstance(value,int):
            return value

        modes = {
            "none":
                llama_cpp.LLAMA_SPLIT_MODE_NONE,

            "layer":
                llama_cpp.LLAMA_SPLIT_MODE_LAYER,

            "row":
                llama_cpp.LLAMA_SPLIT_MODE_ROW,
        }

        # Tensor mode is not guaranteed to exist in every installed
        # llama.cpp build.
        tensor_mode = getattr(llama_cpp,"LLAMA_SPLIT_MODE_TENSOR",None)

        if tensor_mode is not None:
            modes["tensor"] = tensor_mode

        try:
            return modes[value.lower()]

        except KeyError as exc:
            raise ModelLoadError(f"Unsupported split_mode: '{value}'.") from exc

    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_flash_attention(value):
        """
        Accept Aura-friendly values while remaining compatible with
        llama-cpp-python versions that expect a boolean.
        """

        if isinstance(value,bool):
            return value

        if value is None:
            return False

        value = str(value).lower()

        if value == "on":
            return True

        if value == "off":
            return False

        if value == "auto":
            return False

        raise ModelLoadError(f"Invalid flash_attention value: '{value}'.")

    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_cache_type(
        value: str,
    ) -> int:
        """
        Convert readable KV cache names into llama.cpp constants.
        """

        name = str(
            value
        ).lower()

        constants = {

            "f32":
                "LLAMA_KV_CACHE_TYPE_F32",

            "f16":
                "LLAMA_KV_CACHE_TYPE_F16",

            "bf16":
                "LLAMA_KV_CACHE_TYPE_BF16",

            "q8_0":
                "LLAMA_KV_CACHE_TYPE_Q8_0",

            "q4_0":
                "LLAMA_KV_CACHE_TYPE_Q4_0",

        }

        constant_name = constants.get(
            name
        )

        if constant_name is None:

            raise ModelLoadError(
                f"Unsupported KV cache type: '{value}'."
            )

        constant = getattr(
            llama_cpp,
            constant_name,
            None,
        )

        if constant is None:

            raise ModelLoadError(
                f"Installed llama.cpp build does not "
                f"support KV cache type '{value}'."
            )

        return constant

    # ==================================================================
    # Validation
    # ==================================================================

    def _resolve_model_path(self) -> Path:
        """
        Validate and resolve the configured model path.
        """

        raw_path = self._configuration.get_model("model","path")

        if not isinstance(raw_path,str) or not raw_path.strip():
            raise ModelLoadError("No valid llm.model_path is configured.")

        path = Path(raw_path)

        if not path.exists():
            raise ModelLoadError(f"Model does not exist:\n{path}")

        if not path.is_file():
            raise ModelLoadError(f"Expected a GGUF file, got:\n{path}")

        if path.suffix.lower() != ".gguf":
            raise ModelLoadError(f"Unsupported model file:\n{path}")

        return path

    # ==================================================================
    # Generation
    # ==================================================================

    def generate(self, request: GenerationRequest) -> GenerationResponse:

        model = self._require_model()
        self._statistics.generation_started()

        try:
            messages = request.messages
            if messages is not None:
                output = model.create_chat_completion(
                    messages=messages,                    
                    temperature=request.temperature,
                    top_p=request.top_p,
                    top_k=request.top_k,
                    repeat_penalty=request.repeat_penalty,
                    frequency_penalty=request.frequency_penalty,
                    max_tokens=request.max_tokens,
                    stop=list(request.stop),
                    stream=False,
                )
            else:
                output = model(prompt=request.prompt,
                    temperature=request.temperature,
                    top_p=request.top_p,
                    top_k=request.top_k,
                    repeat_penalty=request.repeat_penalty,
                    frequency_penalty=request.frequency_penalty,
                    max_tokens=request.max_tokens,
                    stop=list(request.stop),
                    echo=request.echo,
                    stream=False,
                )

            #text = output["choices"][0]["text"]
            choice = output["choices"][0]
            if messages:
                text = (choice.get("message", {})
                              .get("content", ""))
            else:
                text = choice.get("text", "")
                     
            usage = output.get("usage",{})
            prompt_tokens = usage.get("prompt_tokens",0,)
            completion_tokens = usage.get("completion_tokens",0,)
            total_tokens = usage.get("total_tokens",prompt_tokens + completion_tokens)
            self._statistics.generation_completed(prompt_tokens=prompt_tokens,
                                                  completion_tokens=completion_tokens,
                                                  generation_time=0.0)

            return GenerationResponse(
                request_id=request.request_id,
                content=text,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                generation_time=0.0,
            )

        except Exception:
            self._statistics.generation_completed(
                prompt_tokens=0,
                completion_tokens=0,
                generation_time=0.0,
            )
            raise

    # ------------------------------------------------------------------

    def generate_stream(self ,request: GenerationRequest) -> Iterator[GenerationToken]:

        model = self._require_model()
        self._statistics.generation_started()
        completion_tokens = 0

        try:
            messages = request.messages
            if messages is not None:
                    stream =model.create_chat_completion(
                    messages=       messages,
                    temperature=    request.temperature,
                    top_p=          request.top_p,
                    top_k=          request.top_k,
                    repeat_penalty= request.repeat_penalty,
                    frequency_penalty=request.frequency_penalty,
                    max_tokens=     request.max_tokens,
                    stop=           list(request.stop),
                    stream=         True,
                )
            else:
                stream = model(
                    request.prompt,
                    temperature=request.temperature,
                    top_p=request.top_p,
                    top_k=request.top_k,
                    repeat_penalty=request.repeat_penalty,
                    frequency_penalty=request.frequency_penalty,
                    max_tokens=request.max_tokens,
                    stop=list(request.stop),
                    echo=request.echo,
                    stream=True,
                )

            for index, chunk in enumerate(stream):

                choice = chunk.get("choices", [{}])[0]

                if request.messages:
                    delta = choice.get("delta", {})
                    token = delta.get("content") or ""
                else:
                    token = choice.get("text") or ""

                if not token:
                    continue

                completion_tokens += 1

                yield GenerationToken(
                    request_id=request.request_id,
                    token=token,
                    index=index,
                )

        finally:
            self._statistics.generation_completed(prompt_tokens=0,completion_tokens=completion_tokens,generation_time=0.0,)

    # ==================================================================
    # Internal
    # ==================================================================

    def _build_multimodal_handler(self, model_path: Path):
        """
        Auto-discover a Gemma 4 mmproj beside the active GGUF.
        """
        if "gemma-4" not in model_path.name.lower():
            return None

        if Gemma4ChatHandler is None:
            raise ModelLoadError(
                "Gemma 4 multimodal support requires a "
                "llama-cpp-python build containing Gemma4ChatHandler."
            )

        candidates = sorted(
            p for p in model_path.parent.glob("*mmproj*.gguf")
            if p.is_file()
        )

        if not candidates:
            raise ModelLoadError(
                "Gemma 4 model requires an mmproj GGUF beside the model: "
                f"{model_path.parent}"
            )

        if len(candidates) > 1:
            gemma_candidates = [
                p for p in candidates
                if "gemma-4" in p.name.lower()
            ]

            if len(gemma_candidates) == 1:
                candidates = gemma_candidates
            else:
                raise ModelLoadError(
                    "Multiple mmproj GGUF files found beside "
                    f"{model_path}; keep one Gemma 4 projector."
                )

        return Gemma4ChatHandler(
            clip_model_path=str(candidates[0]),
            verbose=False,
        )

    # ------------------------------------------------------------------

    def _require_model(self) -> Llama:
        if self._model is None:
            raise ModelNotLoaded()

        return self._model

    # ==================================================================
    # Diagnostics
    # ==================================================================

    @property
    def statistics(self) -> RuntimeStatistics:

        return self._statistics

    # ------------------------------------------------------------------

    @property
    def loaded(self) -> bool:

        return self._model is not None

    # ------------------------------------------------------------------

    @property
    def model_name(self) -> str | None:

        if self._model_path is None:
            return None

        return self._model_path.name

    # ------------------------------------------------------------------

    @property
    def model_path(self) -> Path | None:

        return self._model_path

    # ------------------------------------------------------------------

    @property
    def configuration(self) -> dict:

        return self._configuration.section(
            "llm"
        )
