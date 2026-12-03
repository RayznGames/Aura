/*
==============================================================================
Aura 2.0
web/js/markdown.js

Markdown renderer.

Responsibilities
----------------
• Markdown → HTML
• LaTeX / KaTeX math rendering
• Syntax highlighting
• Render individual elements

This module contains no networking or UI logic.
==============================================================================
*/

(() => {

    "use strict";


    class MarkdownRenderer {

        //==================================================================
        // Public API
        //==================================================================

        render(text) {

            if (
                typeof marked === "undefined" ||
                typeof text !== "string"
            ) {
                return text;
            }

            const math = [];

            const protectedText =
                this._extractMath(text, math);

            let html =
                marked.parse(protectedText);

            html =
                this._restoreMath(html, math);

            return html;
        }


        highlight(element) {

            if (
                typeof hljs === "undefined" ||
                !element
            ) {
                return;
            }

            element
                .querySelectorAll("pre code")
                .forEach((block) => {
                    hljs.highlightElement(block);
                });
        }


        //==================================================================
        // Math extraction
        //==================================================================

        _extractMath(text, math) {

            const codeBlocks = [];


            /*
             * Protect fenced code blocks first.
             *
             * Math inside:
             *
             * ```text
             * $\rightarrow$
             * ```
             *
             * must remain literal.
             */

            let result =
                text.replace(
                    /(```[\s\S]*?```|~~~[\s\S]*?~~~)/g,
                    (match) => {

                        const token =
                            `\uE000CODE${codeBlocks.length}\uE001`;

                        codeBlocks.push({
                            token,
                            value: match
                        });

                        return token;
                    }
                );


            /*
             * Protect inline code.
             */

            result =
                result.replace(
                    /(`+)([\s\S]*?)\1/g,
                    (match) => {

                        const token =
                            `\uE000CODE${codeBlocks.length}\uE001`;

                        codeBlocks.push({
                            token,
                            value: match
                        });

                        return token;
                    }
                );


            /*
             * Display math.
             *
             * Process $$ before $.
             */

            result =
                result.replace(
                    /(?<!\\)\$\$([\s\S]*?)(?<!\\)\$\$/g,
                    (match, expression) => {

                        const token =
                            `\uE000MATH${math.length}\uE001`;

                        math.push({
                            token,
                            expression,
                            display: true
                        });

                        return token;
                    }
                );


            /*
             * Inline math.
             *
             * A closing $ is mandatory.
             *
             * Therefore:
             *
             * $9
             *
             * remains ordinary text.
             */

            result =
                result.replace(
                    /(?<!\\)\$([^\n$]+?)(?<!\\)\$/g,
                    (match, expression) => {

                        const token =
                            `\uE000MATH${math.length}\uE001`;

                        math.push({
                            token,
                            expression,
                            display: false
                        });

                        return token;
                    }
                );


            /*
             * Restore code before Markdown parsing.
             *
             * Math placeholders remain protected.
             */

            result =
                result.replace(
                    /\uE000CODE(\d+)\uE001/g,
                    (match, index) => {
                        return codeBlocks[
                            Number(index)
                        ].value;
                    }
                );


            return result;
        }


        //==================================================================
        // Math restoration
        //==================================================================

        _restoreMath(html, math) {

            if (
                typeof katex === "undefined" ||
                math.length === 0
            ) {
                return html;
            }


            for (const item of math) {

                let rendered;

                try {

                    rendered =
                        katex.renderToString(
                            item.expression,
                            {
                                displayMode:
                                    item.display,

                                throwOnError:
                                    false,

                                strict:
                                    "warn",

                                output:
                                    "htmlAndMathml"
                            }
                        );

                }
                catch {

                    /*
                     * Invalid TeX must never break
                     * the entire message.
                     */

                    rendered =
                        this._escapeHtml(
                            item.display
                                ? `$$${item.expression}$$`
                                : `$${item.expression}$`
                        );
                }


                html =
                    html.replace(
                        item.token,
                        rendered
                    );
            }


            return html;
        }


        //==================================================================
        // Helpers
        //==================================================================

        _escapeHtml(value) {

            const element =
                document.createElement("div");

            element.textContent = value;

            return element.innerHTML;
        }
    }


    //==================================================================
    // Global Singleton
    //==================================================================

    window.Markdown =
        new MarkdownRenderer();

})();