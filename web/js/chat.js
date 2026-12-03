/*
==============================================================================
Aura 2.0
web/js/chat.js

Chat interface.

Responsibilities
----------------
• Render chat messages
• Stream assistant responses
• Send user prompts
• Auto-scroll conversation
• Update conversation title

This module contains no networking logic.

All communication occurs through Protocol.js.
==============================================================================
*/

(() => {

    "use strict";

    class Chat {

        //==================================================================
        // Construction
        //==================================================================

        constructor() {
            this._streamingContent = null;   
            this._history = document.getElementById("chat-history");
            this._title = document.getElementById("conversation-title");
            this._input = document.getElementById("prompt-input");
            this._sendButton = document.getElementById("send-button");
            this._attachmentInput = document.getElementById("image-input");
            this._attachmentButton = document.getElementById("image-button");
            this._emojiButton =document.getElementById("emoji-button");
            this._emojiPicker = null;
            this._attachmentPreview = document.getElementById("image-preview");
            this._attachments = [];
            this._agentButton = document.getElementById("agent-mode-button");
            this._agentOverlay = document.getElementById("agent-plan-overlay");
            this._agentCloseButton = document.getElementById("agent-plan-close");
            this._agentCancelButton = document.getElementById("agent-cancel-button");
            this._agentStatus = document.getElementById("agent-plan-status");
            this._agentGoal = document.getElementById("agent-plan-goal");
            this._agentSteps = document.getElementById("agent-plan-steps");
            this._agentMode = false;
            this._agentRunning = false;
            this._taskPlan = null;
        }

        //==================================================================
        // Initialization
        //==================================================================

        initialize() {
            //Event listeners
            this._sendButton.addEventListener(
                "click",
                () => this._sendPrompt()
            );

            // Delegate the mode-button click from document so the toggle still
            // works if the input controls are replaced after Chat initializes.
            document.addEventListener("click", (event) => {
                const button = event.target.closest("#agent-mode-button");
                if (!button) return;
                event.preventDefault();
                this._setAgentMode(!this._agentMode);
            });

            this._agentCloseButton?.addEventListener("click", () => this._setAgentMode(false));
            this._setAgentMode(false);
            this._agentCancelButton?.addEventListener("click", () => {
                if (this._agentRunning) Protocol.sendEvent("agent.cancel");
            });

            this._input.addEventListener(
                "keydown",
                (event) => this._handleKeyDown(event)
            );

            this._attachmentButton?.addEventListener(
                "click",
                () => this._attachmentInput?.click()
            );

            this._emojiButton?.addEventListener(
                "click",
                () => this._toggleEmojiPicker()
            );

            this._attachmentInput?.addEventListener(
                "change",
                (event) => this._handleImageSelection(event)
            );

            this._input.addEventListener(
                "dragover",
                (event) => this._handleDragOver(event)
            );

            this._input.addEventListener(
                "drop",
                (event) => this._handleDrop(event)
            );
            document.addEventListener("click",(event) => {

                if (
                    !this._emojiPicker ||
                    !this._emojiPicker.classList.contains(
                        "visible"
                    )
                ) {
                    return;
                }

                if (
                    this._emojiButton.contains(event.target) ||
                    this._emojiPicker.contains(event.target)
                ) {
                    return;
                }

                this._closeEmojiPicker();
                        });
            //Messagebus layer packet reception
            Protocol.subscribe("conversation.updated",(packet) => this._updateConversation(packet.payload));
            Protocol.subscribe("chat.begin",() => this._beginAssistantMessage());
            Protocol.subscribe("chat.token",(packet) => this._appendToken(packet.payload));
            Protocol.subscribe("chat.complete",(packet) => this._completeAssistantMessage(packet.payload));
            Protocol.subscribe("agent.progress", (packet) => this._onAgentProgress(packet.payload));
            Protocol.subscribe("agent.step", (packet) => this._onAgentStep(packet.payload));
            Protocol.subscribe("agent.complete", (packet) => this._onAgentComplete(packet.payload));
            Protocol.subscribe("error", (packet) => {
                const payload = packet.payload ?? {};
                if (payload.source === "AgentManager" || this._agentRunning) {
                    this._agentRunning = false;
                    this._sendButton.disabled = false;
                    this._agentCancelButton.disabled = true;
                    this._agentStatus.textContent = payload.message || "Agent failed.";
                }
            });

        }

        _handleDrop(event) {
            event.preventDefault();
            event.stopPropagation();
            this._input.classList.remove("image-drop-target");
            this._addImageFiles(Array.from(event.dataTransfer?.files ?? [])
            );
        }

        _addImageFiles(files) {
            for (const file of files) {

                if (!file.type.startsWith("image/")) {continue;}
                if (file.size > 10 * 1024 * 1024) {continue;}
                const reader = new FileReader();

                reader.onload = () => {
                    this._attachments.push({
                        type: "image",
                        name: file.name,
                        mime_type: file.type,
                        data: reader.result,
                        size: file.size,
                        last_modified: file.lastModified,
                    });
                    this._renderAttachmentPreview();
                };
                reader.readAsDataURL(file);
            }
        }

        _createEmojiList() {
            return [
                "😀", "😃", "😄", "😁",
                "😆", "😅", "🤣", "😂",
                "🙂", "🙃", "😉", "😊",
                "😇", "🥰", "😍", "🤩",
                "😘", "😎", "🤔", "🧐",
                "😐", "😑", "😶", "🙄",
                "😏", "😣", "😥", "😮",
                "🤐", "😯", "😪", "😫",
                "🥱", "😴", "🤗", "🤭",
                "🤫", "🤥", "😌", "😛",
                "😜", "🤪", "😝", "🤓",
                "😎", "🥳", "🤖", "👻",

                "❤️", "🧡", "💛", "💚",
                "💙", "💜", "🖤", "🤍",
                "💔", "❣️", "💕", "💯",

                "👍", "👎", "👌", "✌️",
                "🤞", "🤟", "🤘", "👏",
                "🙌", "🙏", "💪", "👋",

                "🔥", "✨", "⭐", "💡",
                "🎉", "🎊", "🚀", "💻",
                "⚡", "✅", "❌", "⚠️"
            ];
        }
        _createEmojiPicker() {

            const picker =
                document.createElement("div");

            picker.className =
                "emoji-picker";

            picker.setAttribute(
                "role",
                "dialog"
            );

            picker.setAttribute(
                "aria-label",
                "Emoji picker"
            );

            for (
                const emoji of this._createEmojiList()
            ) {

                const button =
                    document.createElement("button");

                button.type =
                    "button";

                button.textContent =
                    emoji;

                button.setAttribute(
                    "aria-label",
                    emoji
                );

                button.addEventListener(
                    "click",
                    () => {

                        this._insertEmoji(emoji);

                        this._closeEmojiPicker();

                    }
                );

                picker.appendChild(button);
            }

            return picker;
        }

        _toggleEmojiPicker() {
            if (!this._emojiPicker) {

                this._emojiPicker =
                    this._createEmojiPicker();

                this._emojiButton
                    .parentElement
                    .appendChild(
                        this._emojiPicker
                    );
            }

            this._emojiPicker
                .classList
                .toggle("visible");
        }

        _closeEmojiPicker() {

            this._emojiPicker
                ?.classList
                .remove("visible");
        }

        _insertEmoji(emoji) {

            const input =
                this._input;

            const start =
                input.selectionStart;

            const end =
                input.selectionEnd;

            const before =
                input.value.slice(
                    0,
                    start
                );

            const after =
                input.value.slice(
                    end
                );

            input.value =
                before +
                emoji +
                after;

            const cursor =
                start +
                emoji.length;

            input.focus();

            input.setSelectionRange(
                cursor,
                cursor
            );

            input.dispatchEvent(
                new Event(
                    "input",
                    {
                        bubbles: true
                    }
                )
            );
        }
        //==================================================================
        // Conversation
        //==================================================================

        _updateConversation(payload) {
            const active = payload.conversations.find(conversation => conversation.id === payload.active);

            if (!active) {
                this._title.textContent ="No Conversation Selected";
                this._history.replaceChildren();
                return;
            }
            this._title.textContent = active.title;
            this._renderConversation(active);
            this._taskPlan = active.metadata?.task_plan ?? null;
            if (this._agentMode && this._taskPlan) this._renderTaskPlan(this._taskPlan);

        }

        _renderConversation(conversation) {

            this._history.replaceChildren();
            this._streamingContent = null;

            for (const message of conversation.messages) {
                this._history.appendChild(
                    this._createMessage(
                        message.role,
                        message.content,
                        message.metadata ?? {},
                        conversation.id
                    )
                );
            }
            this._scrollToBottom();
        }

        //==================================================================
        // Sending
        //==================================================================

        _sendPrompt() {

            const text = this._input.value.trim();

            if (
                text === "" &&
                this._attachments.length === 0
            ) {
                return;
            }

            if (this._agentMode) {
                if (this._agentRunning) return;
                this._agentRunning = true;
                this._sendButton.disabled = true;
                this._agentCancelButton.disabled = false;
                this._agentStatus.textContent = "Starting agent…";
                this._agentGoal.textContent = text;
                this._agentSteps.replaceChildren();
                this._taskPlan = null;
                Protocol.sendEvent("agent.start", {
                    content: text,
                    attachments: this._attachments.map(attachment => ({
                        type: attachment.type,
                        name: attachment.name,
                        mime_type: attachment.mime_type,
                        data: attachment.data,
                    })),
                });
            } else {
                Protocol.sendEvent(
                    "chat.send",
                    {
                        content: text,
                        attachments: this._attachments.map(
                            attachment => ({
                                type: attachment.type,
                                name: attachment.name,
                                mime_type: attachment.mime_type,
                                data: attachment.data,
                            })
                        ),
                    }
                );
            }

            this._input.value = "";
            this._attachments = [];
            this._renderAttachmentPreview();

        }

        _setAgentMode(enabled) {
            this._agentMode = Boolean(enabled);

            // Re-query the button in case the chat controls were replaced.
            this._agentButton = document.getElementById("agent-mode-button");
            if (this._agentButton) {
                this._agentButton.classList.toggle("active", this._agentMode);
                this._agentButton.dataset.mode = this._agentMode ? "agent" : "chat";
                this._agentButton.setAttribute("aria-pressed", String(this._agentMode));
                this._agentButton.textContent = this._agentMode ? "Agent: ON" : "Agent: OFF";
                this._agentButton.title = this._agentMode
                    ? "Agent mode enabled — click to disable"
                    : "Agent mode disabled — click to enable";
                this._agentButton.setAttribute(
                    "aria-label",
                    this._agentMode ? "Disable agent mode" : "Enable agent mode"
                );
            } else {
                console.error('[Aura.Chat] #agent-mode-button was not found in the active document.');
            }

            this._agentOverlay = document.getElementById("agent-plan-overlay");
            this._agentStatus = document.getElementById("agent-plan-status");
            this._agentGoal = document.getElementById("agent-plan-goal");
            this._agentSteps = document.getElementById("agent-plan-steps");

            if (this._agentOverlay) this._agentOverlay.hidden = !this._agentMode;
            if (this._agentMode && this._agentStatus) {
                this._agentStatus.textContent = this._agentRunning
                    ? "Agent is running…"
                    : "Agent mode enabled. Enter a task to begin.";
                if (this._taskPlan) this._renderTaskPlan(this._taskPlan);
            }
        }

        _onAgentProgress(payload = {}) {
            if (payload.task_plan) {
                this._taskPlan = payload.task_plan;
                this._renderTaskPlan(this._taskPlan);
            }
            if (payload.goal && this._agentGoal) this._agentGoal.textContent = payload.goal;
            if (payload.message && this._agentStatus) this._agentStatus.textContent = payload.message;
            if (payload.status === "planning" || payload.status === "running" || payload.status === "cancelling") {
                this._agentRunning = true;
                this._agentCancelButton.disabled = false;
            }
        }

        _onAgentStep(payload = {}) {
            if (payload.task_plan) {
                this._taskPlan = payload.task_plan;
                this._renderTaskPlan(this._taskPlan);
            }
            this._agentStatus.textContent = `Completed step ${(payload.index ?? 0) + 1}.`;
        }

        _onAgentComplete(payload = {}) {
            this._agentRunning = false;
            this._sendButton.disabled = false;
            this._agentCancelButton.disabled = true;
            if (payload.task_plan) {
                this._taskPlan = payload.task_plan;
                this._renderTaskPlan(this._taskPlan);
            }
            this._agentStatus.textContent = payload.status === "cancelled"
                ? "Agent cancelled. Completed results are preserved."
                : "Agent completed.";
        }

        _renderTaskPlan(plan) {
            if (!plan || !this._agentSteps) return;
            this._agentGoal.textContent = plan.goal ?? "";
            this._agentSteps.replaceChildren();
            for (const [index, step] of (plan.steps ?? []).entries()) {
                const item = document.createElement("li");
                item.className = `agent-plan-step ${step.status ?? "pending"}`;
                const heading = document.createElement("div");
                heading.className = "agent-plan-step-title";
                heading.textContent = `${index + 1}. ${step.title ?? `Step ${index + 1}`} — ${step.status ?? "pending"}`;
                item.appendChild(heading);
                if (step.result) {
                    const result = document.createElement("pre");
                    result.className = "agent-plan-step-result";
                    result.textContent = step.result;
                    item.appendChild(result);
                }
                this._agentSteps.appendChild(item);
            }
        }

        //==================================================================
        // Image Attachments
        //==================================================================

        _handleImageSelection(event) {

            for (const file of Array.from(event.target.files ?? [])) {

                if (!file.type.startsWith("image/")) {
                    continue;
                }

                if (file.size > 10 * 1024 * 1024) {
                    continue;
                }

                const reader = new FileReader();

                reader.onload = () => {

                    this._attachments.push({
                        type: "image",
                        name: file.name,
                        mime_type: file.type,
                        data: reader.result,
                    });

                    this._renderAttachmentPreview();

                };

                reader.readAsDataURL(file);
            }

            event.target.value = "";
        }

        ///Appends the attahced images on top of the message bubble sent bu the user.
        _renderAttachment(attachments, conversationId, bubble)
        {
            if (attachments.length > 0 && conversationId) 
            {
                const attachmentContainer = document.createElement("div");
                attachmentContainer.className ="message-attachments";

                for (const attachment of attachments) {

                    if (attachment?.type !== "image") {continue;}
                    if (!attachment.path) {continue;}

                    const image =document.createElement("img");

                    image.className ="message-attachment-image";
                    image.alt =attachment.name || "Attached image";
                    image.src =`/attachments/${encodeURIComponent(conversationId)}/${attachment.path
                            .split("/")
                            .map(part => encodeURIComponent(part))
                            .join("/") }`;

                    attachmentContainer.appendChild(image);
                }

                if (attachmentContainer.children.length > 0) 
                    {bubble.appendChild(attachmentContainer);}
            }
        }

        _renderAttachmentPreview() {

            if (!this._attachmentPreview) {
                return;
            }

            this._attachmentPreview.replaceChildren();

            this._attachments.forEach(
                (attachment, index) => {

                    const item = document.createElement("div");
                    item.className = "chat-image-attachment";

                    const image = document.createElement("img");
                    image.src = attachment.data;
                    image.alt = attachment.name;

                    const remove = document.createElement("button");
                    remove.type = "button";
                    remove.textContent = "×";

                    remove.addEventListener(
                        "click",
                        () => {
                            this._attachments.splice(index, 1);
                            this._renderAttachmentPreview();
                        }
                    );

                    item.appendChild(image);
                    item.appendChild(remove);
                    this._attachmentPreview.appendChild(item);
                }
            );
        }

        _handleKeyDown(event) {

            if (
                event.key === "Enter" &&
                !event.shiftKey
            ) {

                event.preventDefault();

                this._sendPrompt();

            }

        }

        //==================================================================
        // Streaming
        //==================================================================
        _createLoadingWidget() 
        {

            const widget =
                document.createElement("div");

            widget.className =
                "loading-widget";

            widget.setAttribute(
                "role",
                "status"
            );
            widget.setAttribute(
                "aura-label",
                "Thinking..."
            );
            return widget;
        }      

        _beginAssistantMessage() {

            const message =
                this._createMessage(
                    "assistant",
                    ""
                );

            const markdown =
                message.querySelector(
                    ".markdown-content"
                );

            /*
            * Replace the empty Markdown content with
            * the processing widget.
            */
            markdown.replaceChildren(
                this._createLoadingWidget()
            );

            this._streamingContent =
                markdown;
         
            this._history.appendChild(
                message
            );

            this._scrollToBottom();
        }

        _appendToken(payload) {

            if (!this._streamingContent) {return;}

            this._streamingContent.parentElement.classList.add("message-streaming");            
            /*
            * The first token means generation has started.
            * Remove the loading widget and switch the same
            * container to normal streamed Markdown text.
            */
            const widget =this._streamingContent.querySelector(".loading-widget");            
            if (widget) {widget.remove();}
            this._streamingContent.textContent += payload.token ?? "";      

            this._scrollToBottom();            
        }

        _completeAssistantMessage(payload) {

            if (!this._streamingContent) {return;}

            // Work in progress
            const widget = this._streamingContent.querySelector("loading-widget");            
            if (widget) {widget.remove();}

            const bubble = this._streamingContent.parentElement;           

            /*
            * Remove the streaming state.
            */
            bubble.classList.remove("message-streaming");

            /*
            * Safety cleanup in case generation completes
            * without producing any tokens.
            */
            this._streamingContent
                .querySelector(
                    ".loading-widget"
                )
                ?.remove();

            this._addGenerationStatistics(
                bubble,
                payload
            );

            this._streamingContent = null;

            this._scrollToBottom();
        }

        _addGenerationStatistics(message, payload) {
            const statistics =document.createElement("div");
            statistics.className ="generation-statistics";

            const generationTime =Number(payload?.generation_time);
            const completionTokens =Number(payload?.completion_tokens);

            if (!Number.isFinite(generationTime)) {return;}

            const timeText =`${generationTime.toFixed(2)}s`;
            const tokenText = Number.isFinite(completionTokens)? `${completionTokens} tokens`: null;
            statistics.textContent =tokenText? `${timeText} | ${tokenText}`: timeText;
            message.appendChild(statistics);
        }


        //==================================================================
        // Message Creation
        //==================================================================
        _createMessage(role, text,  metadata = {}, conversationId = null) {

            const container = document.createElement("div");
            container.className = `chat-message ${role}`;

            const bubble = document.createElement("div");
            bubble.className = "message-bubble";

            const attachments = Array.isArray(metadata.attachments)? metadata.attachments : [];
            //render Atachments here: 
            this._renderAttachment(attachments, conversationId, bubble)

            const markdown = document.createElement("div");
            markdown.className = "markdown-content";
        
            const html = Markdown.render(text);
           
            markdown.innerHTML = html;
            //Append CodeBlock Copy Button
            this._CopyButton(markdown)           
           
            bubble.appendChild(markdown);
  
            if (role === "assistant" && metadata.generation_time !== undefined) 
            {
                this._addGenerationStatistics(bubble,metadata);
            }      
            container.appendChild(bubble);
            return container;
        }
        
        //==================================================================
        // Helpers
        //==================================================================
        _scrollToBottom() { this._history.scrollTop = this._history.scrollHeight; }

        _CopyButton(markdown)
        {
            markdown.querySelectorAll("pre").forEach((pre) =>{   
            const button = document.createElement("button");
            button.className = "code-copy-button";
            button.type = "button";
            button.textContent = "Copy";
            
            //Grab the code from "code" div inside (pre) the codeblock, 
            button.addEventListener("click", async () => {
                const code = pre.querySelector("code");
                if (!code) {return;}
                //Actual clipboard copy
                await navigator.clipboard.writeText(code.textContent);
                button.textContent = "Copied";
                setTimeout(() => {button.textContent = "Copy";}, 1500);
                });
            pre.appendChild(button);});        
        }
    
    }


    //==========================================================================
    // Global Singleton
    //==========================================================================
    const chat = new Chat();
        window.Chat = chat;
        window.addEventListener(
            "DOMContentLoaded",
            () => chat.initialize()
        );

})();

