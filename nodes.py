import json
import os
import re

# Try V3 API imports (optional)
try:
    from comfy_api.latest import io, ComfyExtension
    V3_AVAILABLE = True
except ImportError:
    V3_AVAILABLE = False
    # Dummy classes for V1 compatibility
    class ComfyNode:
        pass

# Define base class based on API availability
if V3_AVAILABLE:
    BaseNodeClass = io.ComfyNode
else:
    BaseNodeClass = object


class PromptPalette_F(BaseNodeClass):
    # V3 API Schema (only if V3 is available)
    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="PromptPalette_F",
                display_name="Prompt Palette-F",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input(
                        "text",
                        default="",
                        multiline=True
                    ),
                    io.String.Input(
                        "separator",
                        default=", "
                    ),
                    io.Boolean.Input(
                        "trailing_separator",
                        default=False
                    ),
                    io.Boolean.Input(
                        "separator_newline",
                        default=False
                    ),
                    io.Boolean.Input(
                        "add_newline",
                        default=False
                    ),
                    io.String.Input(
                        "preview_override",
                        optional=True,
                        default=""
                    ),
                    io.String.Input(
                        "prefix",
                        optional=True,
                        default="",
                        multiline=True
                    ),
                    io.Boolean.Input(
                        "prefix_separator",
                        default=False
                    ),
                    io.Boolean.Input(
                        "empty_when_no_selection",
                        default=False
                    ),
                ],
                outputs=[
                    io.String.Output(display_name="text"),
                    io.String.Output(display_name="selected_text"),
                    io.String.Output(display_name="selected_list"),
                ]
            )

    # V1 API INPUT_TYPES (always available)
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": (
                    "STRING",
                    {"default": "", "multiline": True},
                )
            },
            "optional": {
                "separator": ("STRING", {
                    "default": ", ",
                    "tooltip": "Separator used to join selected phrases (default: \", \"). Use empty string for no separator.",
                }),
                "trailing_separator": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append the separator after the last phrase too.",
                }),
                "separator_newline": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append a newline after each separator (one phrase per line in output).",
                }),
                "add_newline": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append a newline at the very end of the output.",
                }),
                "preview_override": ("STRING", {"default": ""}),
                "prefix": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "Text prepended before the joined body. Useful for chaining multiple nodes.",
                }),
                "prefix_separator": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Insert the separator between prefix and body. OFF = plain prefix+body concat.",
                }),
                "empty_when_no_selection": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "When no phrase is selected, output Python None on all three outputs (no prefix, no newline). Targets switches like rgthree Any Switch that check `value is None` to route to another input.",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "LIST")
    RETURN_NAMES = ("text", "selected_text", "selected_list")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def remove_group_tags_with_escape(line):
        """Remove group tags [group] while preserving escaped brackets \[ \]"""
        # 1. Replace escaped brackets with placeholders
        line = line.replace(r'\[', '___ESC_OPEN___')
        line = line.replace(r'\]', '___ESC_CLOSE___')

        # 2. Remove group tags
        line = re.sub(r'\s*\[[^\]]+\]', '', line)

        # 3. Restore escaped brackets as literal brackets
        line = line.replace('___ESC_OPEN___', '[')
        line = line.replace('___ESC_CLOSE___', ']')

        return line.strip()

    @staticmethod
    def strip_weight_notation(phrase):
        """Strip weight notation: (text:1.5) -> text. Handles nested parens by
        repeatedly unwrapping outermost (...:number). Plain parens like (text)
        without a numeric weight are left intact."""
        prev = None
        current = phrase.strip()
        while prev != current:
            prev = current
            m = re.fullmatch(r'\(\s*(.+?)\s*:\s*-?\d*\.?\d+\s*\)', current)
            if m:
                current = m.group(1).strip()
        return current

    @classmethod
    def execute(cls, text, prefix="", separator=", ", add_newline=False,
                separator_newline=False, trailing_separator=False,
                preview_override="", prefix_separator=False,
                empty_when_no_selection=False):
        # Defensive coercion: prefix can occasionally arrive as a non-string
        # (e.g. boolean False from a widget whose value got out of sync, or
        # from an older save where a BOOLEAN widget occupied this input
        # position). Without this guard, str(False) would yield "False" and
        # it would be prepended to the output.
        if not isinstance(prefix, str):
            prefix = ""

        lines = text.split("\n")
        filtered_lines = []
        for line in lines:
            # Skip empty lines
            if not line.strip():
                continue
            # Skip commented lines (// for toggle, # for description)
            if line.strip().startswith("//") or line.strip().startswith("#"):
                continue
            # Remove inline comments
            if "//" in line:
                line = line.split("//")[0].rstrip()
            # Remove group tags [group] from line with escape support
            line = cls.remove_group_tags_with_escape(line)
            if line:  # Only add non-empty lines after tag removal
                filtered_lines.append(line)

        # Build the selected-words list (weights stripped).
        # This output reflects the actual selection regardless of
        # prefix/separator/preview_override settings.
        selected_list = [cls.strip_weight_notation(p) for p in filtered_lines]
        selected_list = [p for p in selected_list if p]
        selected_text = "\n".join(selected_list)

        # If preview_override is set, the main text output uses the override
        # directly (temporary edit). The list outputs still reflect the real
        # selection so downstream nodes can keep using them.
        # preview_override always wins over empty_when_no_selection — if the
        # user has explicitly edited preview content, that's their intent.
        if preview_override:
            if V3_AVAILABLE:
                return io.NodeOutput(preview_override, selected_text, selected_list)
            else:
                return (preview_override, selected_text, selected_list)

        # Empty-selection short-circuit: when the user enables
        # `empty_when_no_selection` and no phrase survived filtering (no
        # `//`-active line), emit Python None on every output. This is
        # the value that switch / router nodes (e.g. rgthree's Any Switch,
        # which does `value is None`) treat as "skip this input". The
        # downstream execution still RUNS (unlike ExecutionBlocker) so
        # individual switch/conditional nodes can decide what to do —
        # they typically pass through the next non-None input.
        # NOTE: downstream nodes that don't handle None gracefully may
        # error on this value. Users connecting to such nodes should keep
        # the toggle OFF, or insert a switch/None-handler in between.
        if empty_when_no_selection and not filtered_lines:
            if V3_AVAILABLE:
                return io.NodeOutput(None, None, None)
            else:
                return (None, None, None)

        # Join with custom separator
        if separator == "":
            # No separator, no newlines
            result = "".join(filtered_lines)
        else:
            # Add newline to separator if requested
            effective_separator = separator + "\n" if separator_newline else separator
            result = effective_separator.join(filtered_lines)

        if prefix:
            # Only insert separator between prefix and content when explicitly
            # requested AND both sides have content; otherwise plain concat.
            if prefix_separator and separator != "" and filtered_lines:
                effective_separator = separator + "\n" if separator_newline else separator
                result = prefix + effective_separator + result
            else:
                result = prefix + result

        # Add trailing separator if requested
        if trailing_separator and separator != "" and filtered_lines:
            effective_separator = separator + "\n" if separator_newline else separator
            if add_newline:
                # Add trailing separator before the final newline
                result += effective_separator
            else:
                result += effective_separator

        if add_newline:
            result += "\n"

        # Return format depends on API version
        if V3_AVAILABLE:
            return io.NodeOutput(result, selected_text, selected_list)
        else:
            return (result, selected_text, selected_list)


class SimpleMultiConcatText(BaseNodeClass):
    """Concatenate up to 5 text inputs with an optional separator. UI-less utility."""

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="SimpleMultiConcatText",
                display_name="Simple Multi Concat Text",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input("text1", optional=True, default=""),
                    io.String.Input("text2", optional=True, default=""),
                    io.String.Input("text3", optional=True, default=""),
                    io.String.Input("text4", optional=True, default=""),
                    io.String.Input("text5", optional=True, default=""),
                    io.String.Input("separator", default=""),
                    io.Boolean.Input("separator_newline", default=False),
                    io.Boolean.Input("add_newline", default=False),
                    io.Boolean.Input("unescape_inputs", default=False, optional=True),
                ],
                outputs=[
                    io.String.Output(display_name="text"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "text1": ("STRING", {"forceInput": True}),
                "text2": ("STRING", {"forceInput": True}),
                "text3": ("STRING", {"forceInput": True}),
                "text4": ("STRING", {"forceInput": True}),
                "text5": ("STRING", {"forceInput": True}),
                "separator": ("STRING", {
                    "default": "",
                    "tooltip": "Separator inserted between non-empty inputs (default: empty string). \\n / \\t / \\r are read as newline / tab / carriage return.",
                }),
                "separator_newline": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append a newline after each separator.",
                }),
                "add_newline": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append a newline at the end of the output. Skipped when there are no non-empty inputs.",
                }),
                "unescape_inputs": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Also read \\n / \\t / \\r inside text1-text5 as newline / tab / carriage return. Leave OFF for text that holds real backslashes (Windows paths, regex).",
                }),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def _unescape(s):
        """Turn the typed sequences \\n / \\r / \\t into the real characters."""
        return s.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")

    @classmethod
    def execute(cls, text1="", text2="", text3="", text4="", text5="",
                separator="", separator_newline=False, add_newline=False,
                unescape_inputs=False):
        raw_inputs = [text1, text2, text3, text4, text5]
        # Coerce non-string / None to "" so unconnected slots don't break us.
        valid_inputs = [t for t in raw_inputs if isinstance(t, str) and t != ""]

        if not isinstance(separator, str):
            separator = ""

        # Expand escape sequences so the single-line separator widget can hold
        # a newline / tab / CR by typing \n / \t / \r (same as GetFirstWord's
        # literal stop_word). The wired text inputs are converted only when
        # unescape_inputs is ON: they may legitimately contain backslashes
        # (Windows paths, regex, LaTeX).
        separator = cls._unescape(separator)
        if unescape_inputs:
            valid_inputs = [cls._unescape(t) for t in valid_inputs]

        # separator_newline appends a newline to the separator. When separator
        # is empty AND separator_newline is on, the effective separator becomes
        # a bare "\n" so inputs are joined line-by-line.
        effective_separator = separator + "\n" if separator_newline else separator
        result = effective_separator.join(valid_inputs)

        if add_newline and valid_inputs:
            result += "\n"

        if V3_AVAILABLE:
            return io.NodeOutput(result)
        else:
            return (result,)


class SimpleKeyValueJson(BaseNodeClass):
    """Build a flat JSON object from key / value text pairs. UI-less utility.

    Meant for handing labeled text to an LLM: {"key1": "value1", ...}.
    Values are text only and there is no nesting.
    """

    # Number of key / value pairs. New pairs would have to be appended AFTER
    # the option inputs to keep saved widgets_values index-stable.
    PAIR_COUNT = 5

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            inputs = []
            for i in range(1, cls.PAIR_COUNT + 1):
                inputs.append(io.String.Input(f"key{i}", default="", optional=True))
                inputs.append(io.String.Input(f"value{i}", default="", multiline=True, optional=True))
            inputs.append(io.Boolean.Input("skip_empty_values", default=False, optional=True))
            inputs.append(io.Boolean.Input("pretty", default=False, optional=True))
            return io.Schema(
                node_id="SimpleKeyValueJson",
                display_name="Simple Key Value JSON",
                category="Prompt Palette-F",
                inputs=inputs,
                outputs=[
                    io.String.Output(display_name="json"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        optional = {}
        for i in range(1, cls.PAIR_COUNT + 1):
            optional[f"key{i}"] = ("STRING", {
                "default": "",
                "tooltip": "Key (label) of this pair. A pair with an empty key is left out.",
            })
            optional[f"value{i}"] = ("STRING", {
                "default": "",
                "multiline": True,
                "tooltip": "Value text of this pair. Type it here or wire a STRING into this field.",
            })
        optional["skip_empty_values"] = ("BOOLEAN", {
            "default": False,
            "tooltip": "Leave out pairs whose value is empty (or whitespace only).",
        })
        optional["pretty"] = ("BOOLEAN", {
            "default": False,
            "tooltip": "Indent the JSON over several lines instead of one compact line.",
        })
        return {"required": {}, "optional": optional}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("json",)
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @classmethod
    def build(cls, pairs, skip_empty_values=False, pretty=False):
        """pairs: iterable of (key, value). Returns the JSON text."""
        data = {}
        for key, value in pairs:
            if key is None:
                continue
            key = (key if isinstance(key, str) else str(key)).strip()
            if key == "":
                continue
            if value is None:
                value = ""
            elif not isinstance(value, str):
                value = str(value)
            if skip_empty_values and value.strip() == "":
                continue
            # A repeated key keeps its first position and takes the last value.
            data[key] = value
        # ensure_ascii=False: keep Japanese etc. readable for the LLM.
        return json.dumps(data, ensure_ascii=False, indent=2 if pretty else None)

    @classmethod
    def execute(cls, skip_empty_values=False, pretty=False, **kwargs):
        pairs = [
            (kwargs.get(f"key{i}"), kwargs.get(f"value{i}"))
            for i in range(1, cls.PAIR_COUNT + 1)
        ]
        result = cls.build(pairs, skip_empty_values=bool(skip_empty_values), pretty=bool(pretty))

        if V3_AVAILABLE:
            return io.NodeOutput(result)
        else:
            return (result,)


class SimpleCastNumbersToString(BaseNodeClass):
    """Join up to 4 numbers (INT / FLOAT) into one string. UI-less utility.

    1024, 768 with "x" -> "1024x768"; 16, 9 with ":" -> "16:9".
    A single wired number is fine: it is just converted to text.
    """

    # Number of number slots. New slots would have to be appended AFTER the
    # option inputs to keep saved widgets_values index-stable.
    NUMBER_COUNT = 4

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            inputs = []
            for i in range(1, cls.NUMBER_COUNT + 1):
                # Union slot "INT,FLOAT" so either number type can be wired.
                # MultiType is a newer comfy_api addition - fall back to FLOAT.
                try:
                    inputs.append(io.MultiType.Input(
                        f"number{i}", types=[io.Int, io.Float], optional=True,
                    ))
                except Exception:
                    inputs.append(io.Float.Input(f"number{i}", optional=True, force_input=True))
            inputs.append(io.String.Input("separator", default=",", optional=True))
            inputs.append(io.Int.Input("max_decimals", default=6, min=0, max=15, optional=True))
            return io.Schema(
                node_id="SimpleCastNumbersToString",
                display_name="Simple Cast Numbers to String",
                category="Prompt Palette-F",
                inputs=inputs,
                outputs=[
                    io.String.Output(display_name="text"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        optional = {}
        for i in range(1, cls.NUMBER_COUNT + 1):
            optional[f"number{i}"] = ("INT,FLOAT", {
                "forceInput": True,
                "tooltip": "A number to join (INT or FLOAT). Unconnected slots are skipped.",
            })
        optional["separator"] = ("STRING", {
            "default": ",",
            "tooltip": "Text placed between the numbers, e.g. , or x or : (default: ,). \\n / \\t / \\r are read as newline / tab / carriage return.",
        })
        optional["max_decimals"] = ("INT", {
            "default": 6,
            "min": 0,
            "max": 15,
            "tooltip": "FLOAT values are rounded to at most this many decimal places and trailing zeros are dropped (1.50 -> 1.5, 2.0 -> 2). INT values are never changed.",
        })
        return {"required": {}, "optional": optional}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def format_number(value, max_decimals=6):
        """Number -> text, or None when the value is not a number (slot skipped)."""
        if value is None:
            return None
        if isinstance(value, bool):
            return str(int(value))
        if isinstance(value, int):
            return str(value)
        if isinstance(value, str):
            # A numeric string arriving through a loosely typed link.
            s = value.strip()
            if s == "":
                return None
            try:
                value = int(s)
                return str(value)
            except ValueError:
                pass
            try:
                value = float(s)
            except ValueError:
                return None
        if not isinstance(value, float):
            # numpy scalars, 0-dim tensors and the like.
            try:
                value = float(value)
            except Exception:
                return None
        if value != value or value in (float("inf"), float("-inf")):
            return str(value)  # nan / inf / -inf
        try:
            digits = max(0, min(15, int(max_decimals)))
        except Exception:
            digits = 6
        text = f"{value:.{digits}f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        if text in ("-0", ""):
            text = "0"
        return text

    @classmethod
    def execute(cls, separator=",", max_decimals=6, **kwargs):
        if not isinstance(separator, str):
            separator = ","
        separator = separator.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")

        parts = []
        for i in range(1, cls.NUMBER_COUNT + 1):
            text = cls.format_number(kwargs.get(f"number{i}"), max_decimals)
            if text is not None:
                parts.append(text)
        result = separator.join(parts)

        if V3_AVAILABLE:
            return io.NodeOutput(result)
        else:
            return (result,)


class GetFirstWord(BaseNodeClass):
    """Return the portion of text before the first occurrence of stop_word. UI-less utility."""

    # Windows-invalid filename characters: <>:"/\|?* and control chars 0x00-0x1F.
    _WINDOWS_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="GetFirstWord",
                display_name="Get First Word",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input("text", optional=True, default=""),
                    io.String.Input("stop_word", default=","),
                    io.Boolean.Input("use_regex", default=False),
                    io.Boolean.Input("trim", default=True),
                    io.Boolean.Input("remove_invalid_filename_chars", default=False),
                    io.Boolean.Input("add_trailing_slash", default=False),
                ],
                outputs=[
                    io.String.Output(display_name="text"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "text": ("STRING", {"forceInput": True}),
                "stop_word": ("STRING", {
                    "default": ",",
                    "tooltip": "Output everything before the first occurrence of this string (default: comma). Escape sequences \\n, \\r, \\t are expanded so newlines/tabs can be typed in the single-line widget. When use_regex is ON, this is interpreted as a regular expression instead and escape expansion is skipped.",
                }),
                "use_regex": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Interpret stop_word as a regular expression. Invalid patterns fall through (return the whole text). When ON, escape expansion is skipped — write \\n / \\t directly in the regex.",
                }),
                "trim": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Strip leading/trailing whitespace and newlines from the result.",
                }),
                "remove_invalid_filename_chars": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Remove characters Windows forbids in filenames: <>:\"/\\|?* and control chars, plus trailing dots/spaces.",
                }),
                "add_trailing_slash": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append a / to use the result as a folder path. Skipped when the result is empty.",
                }),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @classmethod
    def process_one(cls, text, stop_word, use_regex, trim,
                    remove_invalid_filename_chars, add_trailing_slash):
        """Core transform — shared with GetFirstWordList. Returns a string."""
        if not isinstance(text, str):
            text = ""
        if not isinstance(stop_word, str):
            stop_word = ","

        if use_regex:
            # Regex mode: don't pre-expand escapes — \n / \t / \r are valid regex
            # syntax and will be interpreted by `re` itself. Invalid patterns
            # fall through to "return the whole text" instead of erroring.
            if stop_word != "":
                try:
                    m = re.search(stop_word, text)
                    result = text[:m.start()] if m else text
                except re.error:
                    result = text
            else:
                result = text
        else:
            # Literal mode: expand common escape sequences so a single-line widget
            # can specify newline/tab/CR as the stop_word by typing \n / \r / \t.
            # Wire-connected stop_word values that already contain real newlines
            # are unaffected (no \n substring to replace).
            stop_word = stop_word.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
            # Split by stop_word; an empty stop_word would raise ValueError on str.split,
            # so fall through to the whole text in that case.
            if stop_word != "":
                result = text.split(stop_word, 1)[0]
            else:
                result = text

        if trim:
            result = result.strip()

        if remove_invalid_filename_chars:
            result = cls._WINDOWS_INVALID_CHARS.sub("", result)
            # Windows also forbids trailing dots and spaces in filenames.
            result = result.rstrip(". ")

        if add_trailing_slash and result != "":
            result += "/"

        return result

    @classmethod
    def execute(cls, text="", stop_word=",", use_regex=False, trim=True,
                remove_invalid_filename_chars=False, add_trailing_slash=False):
        result = cls.process_one(
            text, stop_word, use_regex, trim,
            remove_invalid_filename_chars, add_trailing_slash,
        )
        if V3_AVAILABLE:
            return io.NodeOutput(result)
        else:
            return (result,)


class GetFirstWordList(BaseNodeClass):
    """Apply Get First Word to every item in a LIST input. UI-less utility."""

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="GetFirstWordList",
                display_name="Get First Word (List)",
                category="Prompt Palette-F",
                inputs=[
                    # V3 has no first-class LIST input — declare String here
                    # and rely on V1 INPUT_TYPES "LIST" for the real slot type.
                    # ComfyUI passes the actual Python list at execute time.
                    io.String.Input("items", optional=True),
                    io.String.Input("stop_word", default=","),
                    io.Boolean.Input("use_regex", default=False),
                    io.Boolean.Input("trim", default=True),
                    io.Boolean.Input("remove_invalid_filename_chars", default=False),
                    io.Boolean.Input("add_trailing_slash", default=False),
                    io.String.Input("text_separator", default=", "),
                ],
                outputs=[
                    io.String.Output(display_name="text"),
                    io.String.Output(display_name="list"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "items": ("LIST", {"forceInput": True}),
                "stop_word": ("STRING", {
                    "default": ",",
                    "tooltip": "Same semantics as Get First Word's stop_word. Escape sequences \\n, \\r, \\t are expanded when use_regex is OFF.",
                }),
                "use_regex": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Interpret stop_word as a regular expression. Invalid patterns fall through (return the item as-is).",
                }),
                "trim": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Strip leading/trailing whitespace and newlines from each result.",
                }),
                "remove_invalid_filename_chars": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Remove Windows-forbidden filename characters (<>:\"/\\|?* and control chars, plus trailing dots/spaces) from each result.",
                }),
                "add_trailing_slash": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Append / to non-empty results.",
                }),
                "text_separator": ("STRING", {
                    "default": ", ",
                    "tooltip": "Separator used to join all results into the `text` output. The `list` output is unaffected.",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "LIST")
    RETURN_NAMES = ("text", "list")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @classmethod
    def execute(cls, items=None, stop_word=",", use_regex=False, trim=True,
                remove_invalid_filename_chars=False, add_trailing_slash=False,
                text_separator=", "):
        # Defensive coercion: an unconnected slot or a wrong-typed upstream
        # shouldn't crash the node. Accept list/tuple/set as list-like; treat
        # a bare string as a single-item list; anything else becomes empty.
        if items is None:
            items = []
        elif isinstance(items, (tuple, set)):
            items = list(items)
        elif isinstance(items, str):
            items = [items] if items else []
        elif not isinstance(items, list):
            items = []

        if not isinstance(text_separator, str):
            text_separator = ", "

        results = []
        for item in items:
            if item is None:
                continue
            text = item if isinstance(item, str) else str(item)
            results.append(GetFirstWord.process_one(
                text, stop_word, use_regex, trim,
                remove_invalid_filename_chars, add_trailing_slash,
            ))

        text_out = text_separator.join(results)

        if V3_AVAILABLE:
            return io.NodeOutput(text_out, results)
        else:
            return (text_out, results)


class PromptTabs(BaseNodeClass):
    """Notepad-style node holding any number of named prompt tabs.

    The visible ``text`` widget is the editor for the active tab; ``tabs_data``
    is a hidden JSON store managed entirely by ``web/prompt_tabs.js`` holding
    ``{"tabs": [{"name", "text"}], "active": int}``. Python emits whatever the
    active editor currently holds plus the active tab's name, so the node
    degrades to a plain text box (with an empty label) if the frontend
    extension fails to load. Do not move tab-selection logic into Python —
    ``_active_label`` only reads the name the frontend already chose.
    """

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="PromptTabs",
                display_name="Prompt Tabs",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input(
                        "text",
                        multiline=True,
                        default="",
                        tooltip="Text of the currently selected tab.",
                    ),
                    io.String.Input(
                        "tabs_data",
                        default="",
                        tooltip="Internal tab storage (managed by the UI).",
                    ),
                ],
                outputs=[
                    io.String.Output(display_name="text"),
                    io.String.Output(display_name="label"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                # Editor for the active tab. The frontend swaps its contents
                # when you switch tabs; its value at run time IS the output.
                "text": ("STRING", {
                    "multiline": True,
                    "default": "",
                    "tooltip": "Text of the currently selected tab.",
                }),
                # Master store for every tab. Hidden and driven entirely by
                # web/prompt_tabs.js. Holds JSON: {"tabs": [{"name", "text"}],
                # "active": int}. Not meant to be edited by hand.
                "tabs_data": ("STRING", {
                    "default": "",
                    "tooltip": "Internal tab storage (managed by the UI).",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("text", "label")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def _active_label(tabs_data):
        # Pull the active tab's name out of the JSON the frontend maintains.
        # Any malformed/missing data degrades to an empty label.
        try:
            data = json.loads(tabs_data) if tabs_data else None
        except (ValueError, TypeError):
            return ""
        if not isinstance(data, dict):
            return ""
        tabs = data.get("tabs")
        active = data.get("active", 0)
        if not isinstance(tabs, list) or not isinstance(active, int):
            return ""
        if not (0 <= active < len(tabs)):
            return ""
        name = tabs[active].get("name") if isinstance(tabs[active], dict) else None
        return name if isinstance(name, str) else ""

    @classmethod
    def execute(cls, text="", tabs_data=""):
        label = cls._active_label(tabs_data)
        if V3_AVAILABLE:
            return io.NodeOutput(text, label)
        else:
            return (text, label)


class NodeValueTemplate(BaseNodeClass):
    """Output a string with %NodeTitle.widget% tokens resolved from other nodes.

    Mirrors ComfyUI's SaveImage ``filename_prefix`` substitution
    (``%KSampler.seed%`` style): the visible ``template`` widget keeps the raw
    ``%Title.widget%`` text, while the frontend (``web/node_value_template.js``)
    resolves every token against the current graph at queue time and injects
    the resolved string into the prompt before it reaches the backend.

    Resolution MUST happen in the frontend because node titles and live widget
    values only exist there (the backend prompt carries node ids + input values,
    not titles). Python therefore only passes the ``template`` through; if the
    frontend extension fails to load, the node degrades to emitting the raw
    template (tokens left intact) instead of crashing.
    """

    _ON_MISSING_OPTIONS = ["Leave as-is", "Empty string", "Error (stop the job)"]
    # Must match MISSING_SENTINEL in web/node_value_template.js.
    _MISSING_SENTINEL = "\x01NVT_MISSING\x01"

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="NodeValueTemplate",
                display_name="Node Value Template",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input(
                        "template",
                        default="",
                        multiline=True,
                    ),
                    io.Combo.Input(
                        "on_missing",
                        options=cls._ON_MISSING_OPTIONS,
                        default=cls._ON_MISSING_OPTIONS[0],
                        optional=True,
                    ),
                ],
                outputs=[
                    io.String.Output(display_name="text"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "template": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": (
                        "Text with %NodeTitle.widget% tokens. Each token is "
                        "replaced by the current value of the named widget on "
                        "the node whose title matches NodeTitle, like "
                        "SaveImage's filename_prefix. Resolved in the frontend "
                        "at queue time; unresolvable tokens are left as-is."
                    ),
                }),
            },
            "optional": {
                "on_missing": ("COMBO", {
                    "options": cls._ON_MISSING_OPTIONS,
                    "default": cls._ON_MISSING_OPTIONS[0],
                    "tooltip": (
                        "What to do with a %Node.widget% token whose node or "
                        "widget does not exist in the graph. Leave as-is: keep "
                        "the token text. Empty string: replace it with nothing. "
                        "Error: stop the job and report the token (an unknown "
                        "modifier is reported too)."
                    ),
                }),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @classmethod
    def execute(cls, template="", on_missing="Leave as-is"):
        # The frontend has already replaced %Title.widget% tokens in the value
        # that reaches us (it also applies `on_missing` — unused here), so
        # this is a straight pass-through. Coerce non-string
        # values defensively (a wrong-typed widget shouldn't crash the node).
        if not isinstance(template, str):
            template = ""
        # In "Error" mode the frontend reports unresolvable tokens by sending
        # the sentinel + token list instead of the text; fail the job here so
        # ComfyUI shows it as a normal node error.
        if template.startswith(cls._MISSING_SENTINEL):
            tokens = [t for t in template[len(cls._MISSING_SENTINEL):].split("\x01") if t]
            raise RuntimeError(
                "[Node Value Template] 解決できないトークンがあります / "
                "unresolved token(s): " + ", ".join(tokens) + "\n"
                "ノード名・ウィジェット名・修飾子を確認するか、on_missing を変更してください / "
                "check the node name, widget name and modifiers, or change on_missing."
            )
        if V3_AVAILABLE:
            return io.NodeOutput(template)
        else:
            return (template,)


class PromptTabsTranslate(BaseNodeClass):
    """Prompt Tabs variant with a per-tab source + translated text pair.

    Each tab holds two independently-editable fields — ``source`` (the original
    prompt) and ``translated`` (its translation) — stored in the hidden
    ``tabs_data`` JSON managed by ``web/prompt_tabs_translate.js`` as
    ``{"tabs": [{"name", "source", "translated"}], "active": int}``. The visible
    ``text`` / ``translated`` widgets are the editors for the active tab.

    Translation itself runs in the frontend on button click via the
    ``/promptpalette_f/translate`` server route below (so it happens immediately,
    not only at queue time). Python only passes the active editors through plus
    the active tab's name, so the node degrades to two plain text boxes if the
    frontend extension fails to load. Do not move tab-selection or translation
    logic into ``execute`` — it only reads what the frontend already chose.
    """

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="PromptTabsTranslate",
                display_name="Prompt Tabs + Translate",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input(
                        "text",
                        multiline=True,
                        default="",
                        tooltip="Source text of the currently selected tab.",
                    ),
                    io.String.Input(
                        "translated",
                        multiline=True,
                        default="",
                        tooltip="Translated text of the currently selected tab (freely editable).",
                    ),
                    io.String.Input(
                        "tabs_data",
                        default="",
                        tooltip="Internal tab storage (managed by the UI).",
                    ),
                ],
                outputs=[
                    io.String.Output(display_name="source"),
                    io.String.Output(display_name="translated"),
                    io.String.Output(display_name="label"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "default": "",
                    "tooltip": "Source text of the currently selected tab.",
                }),
                "translated": ("STRING", {
                    "multiline": True,
                    "default": "",
                    "tooltip": "Translated text of the currently selected tab (freely editable).",
                }),
                "tabs_data": ("STRING", {
                    "default": "",
                    "tooltip": "Internal tab storage (managed by the UI).",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("source", "translated", "label")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def _active_label(tabs_data):
        # Pull the active tab's name out of the JSON the frontend maintains.
        # Any malformed/missing data degrades to an empty label.
        try:
            data = json.loads(tabs_data) if tabs_data else None
        except (ValueError, TypeError):
            return ""
        if not isinstance(data, dict):
            return ""
        tabs = data.get("tabs")
        active = data.get("active", 0)
        if not isinstance(tabs, list) or not isinstance(active, int):
            return ""
        if not (0 <= active < len(tabs)):
            return ""
        name = tabs[active].get("name") if isinstance(tabs[active], dict) else None
        return name if isinstance(name, str) else ""

    @classmethod
    def execute(cls, text="", translated="", tabs_data=""):
        if not isinstance(text, str):
            text = ""
        if not isinstance(translated, str):
            translated = ""
        label = cls._active_label(tabs_data)
        if V3_AVAILABLE:
            return io.NodeOutput(text, translated, label)
        else:
            return (text, translated, label)


class _PPFReasoningCutOff(RuntimeError):
    """The model spent the whole max_length budget inside a <think> block."""


_PPF_REASONING_CUT_OFF_MSG = (
    "モデルが思考（<think>）の途中で max_length に達し、回答が出力されません"
    "でした。`max_length` を増やすか、思考を行わないモデルを使ってください。\n"
    "EN: The model ran out of max_length while still reasoning (<think>), so "
    "no answer was produced. Raise `max_length` or use a non-thinking model."
)


def _ppf_strip_reasoning(text):
    """Drop a leading <think>...</think> block from generated text.

    The Qwen tokenizers (Qwen3, Qwen3.5 / 3.6 / 3.8, Qwen3-VL) keep <think> and
    </think> as ordinary tokens, so they survive clip.decode(); Gemma4's decode
    rewrites its thought channel into the same tags. We always ask for
    thinking=False, but a model that reasons anyway would otherwise leak its
    reasoning into the output. Same rule as ComfyUI's TextGenerate node: only a
    block that OPENS the text counts as reasoning. A block that never closes
    means max_length cut the model off before it answered - that raises."""
    if not isinstance(text, str):
        return text
    reasoning, closed, answer = text.partition("</think>")
    if not reasoning.lstrip().startswith("<think>"):
        return text
    if not closed:
        raise _PPFReasoningCutOff(_PPF_REASONING_CUT_OFF_MSG)
    return answer.strip()


def _ppf_generate_ids(clip, tokens, max_length):
    """clip.generate with the fixed (greedy) settings both Gemma nodes use.

    mtp=False turns off speculative decoding with the checkpoint's
    multi-token-prediction head (Qwen3.5 / 3.6 / 3.8 checkpoints that ship
    one). ComfyUI enables it by default for text-only prompts, where it can
    return degenerate repeated text or abort on the CUDA graph capture; it is
    only a speed-up, so these nodes do without it. Older ComfyUI builds have no
    mtp / extended keyword arguments, hence the TypeError fallbacks."""
    settings = dict(
        do_sample=False,
        max_length=int(max_length),
        temperature=0.7,
        top_k=40,
        top_p=0.9,
        min_p=0.0,
        repetition_penalty=1.0,
        presence_penalty=0.0,
        seed=0,
    )
    try:
        return clip.generate(tokens, mtp=False, **settings)
    except TypeError:
        pass
    try:
        return clip.generate(tokens, **settings)
    except TypeError:
        return clip.generate(tokens, max_length=int(max_length))


class GemmaTranslate(BaseNodeClass):
    """Translate text with a Gemma4 text encoder loaded via CLIPLoader.

    Unlike "Prompt Tabs + Translate" (which translates instantly on a button
    click through the googletrans backend route), this node runs an actual LLM
    generation during graph execution. The CLIP it receives must be a Gemma4
    encoder loaded by a standard CLIPLoader (type ``gemma4``); the same
    ``clip.tokenize`` / ``clip.generate`` / ``clip.decode`` calls ComfyUI's own
    ``TextGenerate`` node uses are issued here with a translation instruction
    prompt. Because the model only lives inside the execution context, this node
    cannot translate on its own — it is meant to run as part of a (typically
    dedicated) workflow via Queue Prompt.

    The generated translation is returned on the ``translated`` output and also
    pushed to the frontend (``web/gemma_translate.js``) via the ``ui`` payload so
    it appears in the node's translated field. An optional ``unload_after``
    toggle frees the model from VRAM once the node finishes.
    """

    # UI choice -> language name embedded in the instruction prompt.
    _LANG_NAMES = {
        "English": "English",
        "Japanese": "Japanese",
        "Chinese": "Chinese (Simplified)",
    }

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="GemmaTranslate",
                display_name="Gemma Translate",
                category="Prompt Palette-F",
                inputs=[
                    io.Clip.Input("clip"),
                    io.String.Input("text", multiline=True, default=""),
                    io.Combo.Input(
                        "target_language",
                        options=["English", "Japanese", "Chinese"],
                        default="English",
                    ),
                    io.Int.Input("max_length", default=512, min=1, max=2048),
                    io.Boolean.Input("unload_after", default=False),
                ],
                outputs=[
                    io.String.Output(display_name="source"),
                    io.String.Output(display_name="translated"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clip": ("CLIP", {
                    "tooltip": "A Gemma4 text encoder loaded by a CLIPLoader (type: gemma4). Place the model in ComfyUI/models/text_encoders/.",
                }),
                "text": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "Source text to translate.",
                }),
            },
            "optional": {
                # IMPORTANT: declare the combo as ("COMBO", {"options": [...]}),
                # NOT as a bare option list (["English", ...], {...}).
                # Because every node here subclasses io.ComfyNode, ComfyUI treats
                # them as V3 and runs the inputs through parse_class_inputs, which
                # does `value[0] in DYNAMIC_INPUT_LOOKUP` (a dict). A bare-list
                # combo makes value[0] the option LIST itself → "unhashable type:
                # 'list'" at prompt validation. The "COMBO" string keeps value[0]
                # hashable and moves the options into extra_info (read back via
                # io.Combo.io_type / extra_info["options"] during validation).
                "target_language": ("COMBO", {
                    "options": ["English", "Japanese", "Chinese"],
                    "default": "English",
                    "tooltip": "Language to translate the source text into.",
                }),
                "max_length": ("INT", {
                    "default": 512,
                    "min": 1,
                    "max": 2048,
                    "tooltip": "Maximum number of tokens to generate.",
                }),
                "unload_after": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Unload all models from VRAM after translating. Useful for a dedicated translation-only workflow; affects the whole ComfyUI session's model cache.",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("source", "translated")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def _clean_translation(s):
        """Strip the chatter small instruction-tuned models tend to add around
        the actual translation: code fences, a leading 'Translation:' label, and
        matching surrounding quotes."""
        if not isinstance(s, str):
            return ""
        s = s.strip()
        # Surrounding ```...``` code fence (optionally language-tagged).
        if s.startswith("```"):
            s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
            s = re.sub(r"\n?```$", "", s).strip()
        # Leading label like "Translation:" / "訳文：" / "翻訳結果:".
        s = re.sub(
            r"^(translation|translated text|translated|翻訳|訳文|翻訳結果)\s*[:：]\s*",
            "",
            s,
            flags=re.IGNORECASE,
        )
        # Matching surrounding quotes (ASCII or Japanese).
        if len(s) >= 2 and s[0] in "\"'「" and s[-1] in "\"'」":
            s = s[1:-1].strip()
        return s

    @classmethod
    def _generate(cls, clip, instruction, max_length):
        """Run the Gemma4 generation pipeline, mirroring ComfyUI's TextGenerate
        node. Falls back to a minimal call signature if the installed ComfyUI
        version's clip methods don't accept the extended keyword arguments."""
        try:
            tokens = clip.tokenize(
                instruction, skip_template=False, min_length=1, thinking=False
            )
        except TypeError:
            tokens = clip.tokenize(instruction)

        generated_ids = _ppf_generate_ids(clip, tokens, max_length)

        out = clip.decode(generated_ids)
        return _ppf_strip_reasoning(out if isinstance(out, str) else str(out))

    @classmethod
    def _output(cls, source, translated):
        ui = {"translated": [translated]}
        if V3_AVAILABLE:
            return io.NodeOutput(source, translated, ui=ui)
        return {"ui": ui, "result": (source, translated)}

    @classmethod
    def execute(cls, clip, text="", target_language="English",
                max_length=512, unload_after=False):
        source = text if isinstance(text, str) else ""
        if not source.strip():
            return cls._output(source, "")

        lang = cls._LANG_NAMES.get(target_language, target_language or "English")
        instruction = (
            f"Translate the following text into {lang}. "
            f"Output only the translated text, with no explanations, notes, "
            f"labels, or quotation marks.\n\n"
            f"Text:\n{source}"
        )

        try:
            raw = cls._generate(clip, instruction, max_length)
            translated = cls._clean_translation(raw)
        except Exception as e:
            translated = f"[Gemma Translate error] {type(e).__name__}: {e}"

        if unload_after:
            try:
                import comfy.model_management as mm
                mm.unload_all_models()
                mm.soft_empty_cache()
            except Exception:
                pass

        return cls._output(source, translated)


class GemmaImagePrompt(BaseNodeClass):
    """Generate a text-to-image prompt from an input image (and/or instructions)
    using a Gemma4 vision-capable text encoder loaded via CLIPLoader.

    EXPERIMENTAL / test node. Like GemmaTranslate it runs a real Gemma4 LLM
    generation during graph execution (the same clip.tokenize / clip.generate /
    clip.decode pipeline as ComfyUI's built-in TextGenerate node), but here the
    image is fed to the multimodal tokenizer (clip.tokenize(..., image=image)) so
    Gemma can "look at" it. The node asks the model to describe how to recreate a
    visually similar image while honoring the user's modification instructions,
    and to emit ONLY the prompt in a `POSITIVE:` / `NEGATIVE:` form that is parsed
    into the two outputs.

    The request prompt is adjusted by four settings: free-form modification
    instructions, output style (natural language vs comma-separated Danbooru
    tags), target model (FLUX vs SDXL — affects whether a negative prompt is
    produced), and whether to keep changes minimal or expand the scene with extra
    detail. With no image wired, the prompt is built from the instruction text
    alone. Cannot run standalone (needs a loaded CLIP). Own frontend
    (web/gemma_image_prompt.js, native widgets only) shows the two results.
    Gemma-4-E4B may not fully follow every instruction — this is a test node.
    """

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            # "video" accepts BOTH an IMAGE frame batch (VHS-style loaders,
            # which output IMAGE) and a VIDEO object (ComfyUI core "Load Video",
            # which outputs VIDEO / VideoInput). io.MultiType renders the slot
            # with the union type "IMAGE,VIDEO" so either can be wired.
            # MultiType is a newer comfy_api addition — fall back to IMAGE-only
            # on older builds.
            try:
                video_input = io.MultiType.Input(
                    "video", types=[io.Image, io.Video], optional=True,
                )
            except Exception:
                video_input = io.Image.Input("video", optional=True)
            return io.Schema(
                node_id="GemmaImagePrompt",
                display_name="Gemma Image Prompt",
                category="Prompt Palette-F",
                inputs=[
                    io.Clip.Input("clip"),
                    io.Image.Input("image", optional=True),
                    io.String.Input("instruction", multiline=True, default=""),
                    io.Combo.Input(
                        "output_format",
                        options=["Natural language", "Danbooru tags"],
                        default="Natural language",
                    ),
                    io.Combo.Input(
                        "target_model",
                        options=["FLUX", "SDXL"],
                        default="FLUX",
                    ),
                    io.Combo.Input(
                        "detail_mode",
                        options=["Keep as instructed", "Expand detail"],
                        default="Keep as instructed",
                    ),
                    io.Int.Input("max_length", default=512, min=1, max=2048),
                    io.Boolean.Input("unload_after", default=False),
                    io.Combo.Input(
                        "prompt_mode",
                        options=[
                            "Generate (recreate image)",
                            "Edit instruction (change description)",
                            "Video description (LTXV)",
                        ],
                        default="Generate (recreate image)",
                    ),
                    # Appended last (after prompt_mode) to keep widgets_values
                    # index-stable for workflows saved before these existed.
                    video_input,
                    io.Int.Input("max_frames", default=8, min=1, max=64),
                ],
                outputs=[
                    io.String.Output(display_name="positive"),
                    io.String.Output(display_name="negative"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        # NOTE: combos use the ("COMBO", {"options": [...]}) form, NOT a bare
        # option list — every node here subclasses io.ComfyNode, so a bare-list
        # combo crashes V3 prompt validation with "unhashable type: 'list'".
        return {
            "required": {
                "clip": ("CLIP", {
                    "tooltip": "A Gemma4 text encoder loaded by a CLIPLoader (type: gemma4). Must be a vision-capable Gemma4 build to use the image input.",
                }),
            },
            "optional": {
                "image": ("IMAGE", {
                    "tooltip": "Image to analyze. When connected, Gemma describes how to recreate a similar image. When NOT connected, the prompt is built from the instruction text alone.",
                }),
                "instruction": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "Free-form modification instructions (e.g. 'make it night time, add rain'). Applied on top of the image analysis.",
                }),
                "output_format": ("COMBO", {
                    "options": ["Natural language", "Danbooru tags"],
                    "default": "Natural language",
                    "tooltip": "Output style: fluent natural-language sentences, or a comma-separated list of Danbooru-style tags.",
                }),
                "target_model": ("COMBO", {
                    "options": ["FLUX", "SDXL"],
                    "default": "FLUX",
                    "tooltip": "Intended generation model. FLUX → natural language, negative prompt kept empty. SDXL → also produces a negative prompt.",
                }),
                "detail_mode": ("COMBO", {
                    "options": ["Keep as instructed", "Expand detail"],
                    "default": "Keep as instructed",
                    "tooltip": "Keep as instructed: change only what's requested, add nothing. Expand detail: enrich the scene with extra fitting objects/details.",
                }),
                "max_length": ("INT", {
                    "default": 512,
                    "min": 1,
                    "max": 2048,
                    "tooltip": "Maximum number of tokens to generate.",
                }),
                "unload_after": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Unload all models from VRAM after running. Affects the whole ComfyUI session's model cache (default OFF).",
                }),
                # Appended last to keep widgets_values index-stable for workflows
                # saved before this option existed.
                "prompt_mode": ("COMBO", {
                    "options": [
                        "Generate (recreate image)",
                        "Edit instruction (change description)",
                        "Video description (LTXV)",
                    ],
                    "default": "Generate (recreate image)",
                    "tooltip": "Generate: a text-to-image prompt that recreates a similar image. Edit instruction: a 'change X into Y' editing instruction for image-editing models (e.g. Qwen-Image-Edit) that states both the original element and what it becomes, not just the final result. Video description (LTXV): a single flowing text-to-video prompt (present tense, camera moves, chronological motion) for LTX-2 / LTXV — pair it with the video input.",
                }),
                # Video content prompt generation. Appended after prompt_mode so
                # existing saves keep their widget/slot indices. Accepts EITHER
                # an IMAGE batch of frames (VHS-style loaders output IMAGE) or a
                # VIDEO object (ComfyUI core "Load Video" outputs VIDEO) — the
                # comma union type is resolved by both the frontend's connection
                # check and the backend's validate_node_input. A VIDEO object is
                # converted to a frame batch by _extract_video_frames().
                # Gemma4's tokenizer has a native video= path, Qwen3-VL falls back
                # to treating the frames as multiple stills.
                "video": ("IMAGE,VIDEO", {
                    "tooltip": "Video to analyze: either a VIDEO output (e.g. ComfyUI's Load Video) or an IMAGE batch of frames (e.g. VHS Load Video). When connected, use prompt_mode 'Video description (LTXV)' to describe the motion/scene for a text-to-video model.",
                }),
                "max_frames": ("INT", {
                    "default": 8,
                    "min": 1,
                    "max": 64,
                    "tooltip": "Maximum number of frames sampled from the video before sending to the model (caps VRAM/context; especially important for Qwen3-VL, which treats every frame as a separate still). The first and last frame are always kept and the rest of the budget goes to the moments where the picture changes most, so cuts and gestures are not missed.",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("positive", "negative")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @classmethod
    def _build_request(cls, instruction, image_present, output_format,
                       target_model, detail_mode, prompt_mode,
                       video_present=False, frame_note=""):
        """Assemble the instruction prompt sent to Gemma, adjusted by settings.

        Three modes:
        - Generate: write a text-to-image prompt that recreates a similar image.
        - Edit instruction: write a 'change X into Y' editing instruction for an
          image-editing model (e.g. Qwen-Image-Edit), stating both the original
          element and what it becomes (not just the final result).
        - Video description (LTXV): write a single flowing text-to-video prompt
          (present tense, camera moves, chronological motion) for LTX-2 / LTXV."""
        mode = prompt_mode.lower() if isinstance(prompt_mode, str) else ""
        is_video = "video" in mode
        is_edit = (not is_video) and "edit" in mode
        media_present = image_present or video_present

        if is_video:
            return cls._build_video_request(
                instruction, image_present, video_present, detail_mode,
                frame_note=frame_note)

        lines = [
            "You are an expert prompt engineer for text-to-image diffusion models."
        ]

        if is_edit:
            # --- Edit-instruction mode (for image-editing models) ---
            if image_present:
                lines.append(
                    "Look carefully at the provided image and write an EDITING "
                    "INSTRUCTION for an image-editing model (e.g. Qwen-Image-Edit) "
                    "that transforms this image as requested below."
                )
            else:
                lines.append(
                    "Write an EDITING INSTRUCTION for an image-editing model based "
                    "solely on the user's request below."
                )
            lines.append(
                "Describe the change explicitly: state BOTH the original element "
                "and what it should become (e.g. 'change the red car into a blue "
                "sports car', 'replace the daytime sky with a starry night sky', "
                "'add a cat sitting on the sofa'). Do NOT merely describe the final "
                "image — phrase it as an instruction of what to change from the "
                "original."
            )
            lines.append(
                "Write the instruction as concise natural-language sentences, not "
                "a tag list."
            )
            lines.append(
                "Image-editing models are instruction-based and do not use a "
                "negative prompt — leave the negative prompt empty."
            )
        else:
            # --- Generation mode (text-to-image) ---
            if image_present:
                lines.append(
                    "Look carefully at the provided image and write a prompt that "
                    "would generate a NEW image visually similar to it (same "
                    "subject, composition, style, colors and mood)."
                )
            else:
                lines.append(
                    "Write a text-to-image prompt based solely on the user's "
                    "request below."
                )

            if output_format == "Danbooru tags":
                lines.append(
                    "Write the prompt as a comma-separated list of Danbooru-style "
                    "tags (lowercase, words joined by underscores), ordered from "
                    "most to least important."
                )
            else:
                lines.append(
                    "Write the prompt as fluent, descriptive natural-language "
                    "sentences."
                )

            if target_model == "SDXL":
                lines.append(
                    "The target model is SDXL. Also provide a concise negative "
                    "prompt listing things to avoid (e.g. low quality, blurry, bad "
                    "anatomy, extra fingers, watermark)."
                )
            else:
                lines.append(
                    "The target model is FLUX, which works best with descriptive "
                    "language and does NOT use a negative prompt — leave the "
                    "negative prompt empty."
                )

        if video_present and frame_note:
            lines.append(frame_note)

        if detail_mode == "Expand detail":
            if is_edit:
                lines.append(
                    "Beyond the requested change, add a few complementary edits "
                    "that fit the scene naturally."
                )
            else:
                lines.append(
                    "Beyond any requested changes, enrich the scene with additional "
                    "fitting details and extra objects to make the image more "
                    "elaborate."
                )
        else:
            faithful = " while staying faithful to the source image" if image_present else ""
            lines.append(
                "Apply ONLY the changes explicitly requested" + faithful +
                ". Do not invent or add new objects that were not requested."
            )

        instr = instruction.strip() if isinstance(instruction, str) else ""
        if instr:
            label = "User's requested edit" if is_edit else "User's modification request"
            lines.append(f"{label}: {instr}")
        elif image_present and not is_edit:
            lines.append("No specific changes requested — recreate the image faithfully.")

        lines.append(
            "Output ONLY the prompt — no explanations, no commentary, no markdown, "
            "no code fences. Respond in EXACTLY this format and nothing else:\n"
            "POSITIVE: <the positive prompt>\n"
            "NEGATIVE: <the negative prompt, or leave blank>"
        )
        return "\n".join(lines)

    @classmethod
    def _build_video_request(cls, instruction, image_present, video_present,
                             detail_mode, frame_note=""):
        """Assemble an LTX-2 / LTXV-style text-to-video request prompt.

        LTX-2 prompts work best as a single flowing paragraph in the present
        tense, describing the literal chronological motion, explicit camera
        work, and the scene (shot type, lighting, color, texture, atmosphere).
        Video models are prompted with positive description only, so the
        negative prompt is left empty."""
        lines = [
            "You are an expert prompt engineer for text-to-video diffusion "
            "models such as LTX-2 / LTXV."
        ]

        if video_present:
            lines.append(
                "Watch the provided video carefully and write a prompt that "
                "describes what happens in it so a text-to-video model can "
                "recreate a visually and temporally similar clip."
            )
            if frame_note:
                lines.append(frame_note)
        elif image_present:
            lines.append(
                "Look at the provided image and write a text-to-video prompt "
                "that brings the scene to life with plausible, natural motion."
            )
        else:
            lines.append(
                "Write a text-to-video prompt based solely on the user's "
                "request below."
            )

        lines.append(
            "Write ONE flowing paragraph of 4 to 8 sentences in the present "
            "tense. Do NOT use a comma-separated tag list."
        )
        lines.append(
            "Describe, in chronological order, the literal motion of the "
            "subjects and how the scene changes over time (e.g. 'she shifts her "
            "weight to her left foot and turns her head slowly toward the "
            "camera'), not abstract impressions."
        )
        lines.append(
            "Explicitly describe the camera work with cinematography language "
            "(for example: static frame, pans across, tracks, follows, pushes "
            "in, pulls back, tilts up, circles around, handheld, overhead view) "
            "and state when the view shifts and how the subject looks after the "
            "move."
        )
        lines.append(
            "Set the scene with the shot type/scale, lighting, color palette, "
            "surface textures, and atmosphere."
        )
        lines.append(
            "Text-to-video models are prompted with positive description only "
            "— leave the negative prompt empty."
        )

        if detail_mode == "Expand detail":
            lines.append(
                "Enrich the clip with additional fitting background action and "
                "secondary motion to make it more dynamic and cinematic."
            )
        else:
            faithful = " while staying faithful to the source" if (
                video_present or image_present) else ""
            lines.append(
                "Keep the motion and scene grounded in what is shown or "
                "requested" + faithful +
                "; do not invent unrelated events."
            )

        instr = instruction.strip() if isinstance(instruction, str) else ""
        if instr:
            lines.append(f"User's requested motion/scene: {instr}")
        elif video_present:
            lines.append(
                "No specific changes requested — describe the video's motion "
                "and scene faithfully."
            )

        lines.append(
            "Output ONLY the prompt — no explanations, no commentary, no "
            "markdown, no code fences. Respond in EXACTLY this format and "
            "nothing else:\n"
            "POSITIVE: <the positive prompt>\n"
            "NEGATIVE: <leave blank>"
        )
        return "\n".join(lines)

    @staticmethod
    def _clean(s):
        """Strip code fences and matching surrounding quotes from one field."""
        if not isinstance(s, str):
            return ""
        s = s.strip()
        if s.startswith("```"):
            s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
            s = re.sub(r"\n?```$", "", s).strip()
        if len(s) >= 2 and s[0] in "\"'「" and s[-1] in "\"'」":
            s = s[1:-1].strip()
        return s

    # Placeholders a model may emit for "no negative prompt".
    _EMPTY_NEG = {"", "(empty)", "empty", "none", "(none)", "n/a", "na", "-", "null"}

    @classmethod
    def _parse_pos_neg(cls, text):
        """Pull POSITIVE / NEGATIVE sections out of the generated text. Falls back
        to treating the whole output as the positive prompt if the labels are
        missing."""
        if not isinstance(text, str):
            return "", ""
        s = text.strip()
        if s.startswith("```"):
            s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
            s = re.sub(r"\n?```$", "", s).strip()

        pos_match = re.search(
            r"POSITIVE\s*[:：]\s*(.*?)(?=\n\s*NEGATIVE\s*[:：]|$)",
            s, re.IGNORECASE | re.DOTALL,
        )
        neg_match = re.search(
            r"NEGATIVE\s*[:：]\s*(.*)$", s, re.IGNORECASE | re.DOTALL,
        )
        if pos_match:
            positive = pos_match.group(1).strip()
            negative = neg_match.group(1).strip() if neg_match else ""
        else:
            positive = s
            negative = ""

        positive = cls._clean(positive)
        negative = cls._clean(negative)
        if negative.lower() in cls._EMPTY_NEG:
            negative = ""
        return positive, negative

    @staticmethod
    def _tokenizer_accepts(clip, name):
        """True if the underlying tokenizer's tokenize_with_weights declares an
        explicit parameter called `name` (e.g. Gemma4 has a real `video=`).
        Used so we don't hand `video=` to a tokenizer that would silently drop
        it into **kwargs (e.g. Qwen3-VL, which only understands image=)."""
        try:
            import inspect
            fn = clip.tokenizer.tokenize_with_weights
            return name in inspect.signature(fn).parameters
        except Exception:
            return False

    @staticmethod
    def _extract_video(video):
        """Normalize the `video` input to an (IMAGE frame batch, fps) pair.

        The slot accepts a union type ("IMAGE,VIDEO"), so it can receive either:
          * an IMAGE batch tensor [frames, H, W, C] (VHS-style loaders) — used
            as-is, with an unknown frame rate (a bare batch has no timeline), or
          * a VIDEO object (ComfyUI core "Load Video" → comfy_api VideoInput) —
            its frames and frame rate come from get_components().
        Note that get_components() materializes the WHOLE video in memory; the
        frame selection then caps it to max_frames before it reaches the model.
        Returns (None, None) if a VIDEO object yields no frames."""
        if video is None:
            return None, None
        getter = getattr(video, "get_components", None)
        if callable(getter):
            components = getter()
            rate = getattr(components, "frame_rate", None)
            try:
                fps = float(rate) if rate else None
            except (TypeError, ValueError):
                fps = None
            return getattr(components, "images", None), fps
        return video, None

    @classmethod
    def _extract_video_frames(cls, video):
        """The frames of _extract_video(), for callers that don't need the fps."""
        return cls._extract_video(video)[0]

    # --- Frame selection -----------------------------------------------------
    # Frames are NOT thinned evenly: candidates are taken at roughly one per
    # second, then the budget is spent on the first frame, the last frame and
    # the candidates that changed most from the one before them. That is where
    # the cut, the gesture or the camera move is — exactly what an evenly
    # spaced sample keeps missing on a clip that holds still and then does one
    # thing. Mirrors the sampling in ComfyUI-LLM-Widget.
    _CANDIDATE_FPS = 1.0        # candidate density along the clip
    _CANDIDATE_FACTOR = 4       # candidates per budgeted frame, at least
    _MAX_CANDIDATES = 180       # cap on scored candidates (long clips)
    _SCORE_SIDE = 48            # change is judged on a coarse strided view
    _DEFAULT_FPS = 24.0         # assumed rate when the input carries none

    @classmethod
    def _candidate_indices(cls, total, fps, minimum):
        """Frame indices worth considering: about one per second, the last frame
        always included, capped at _MAX_CANDIDATES. A clip too short to offer
        `minimum` candidates at that rate is sampled faster instead — a five
        second clip has only five candidates at 1 fps, which would leave the
        change scoring nothing to choose between."""
        if total <= 0:
            return []
        try:
            rate = float(fps) or cls._DEFAULT_FPS
        except (TypeError, ValueError):
            rate = cls._DEFAULT_FPS
        step = max(1, int(round(rate / cls._CANDIDATE_FPS)))
        if minimum > 1:
            step = max(1, min(step, total // max(1, minimum - 1)))
        idx = list(range(0, total, step))
        if idx[-1] != total - 1:
            idx.append(total - 1)
        if len(idx) > cls._MAX_CANDIDATES:
            stride = len(idx) / float(cls._MAX_CANDIDATES)
            thinned = [
                idx[min(len(idx) - 1, int(i * stride))]
                for i in range(cls._MAX_CANDIDATES)
            ]
            thinned[-1] = idx[-1]
            idx = sorted(set(thinned))
        return idx

    @classmethod
    def _change_scores(cls, frames, indices):
        """Mean absolute difference of each candidate from the previous one.

        Scored on a strided (cheap) view of the frames: what matters is that the
        composition moved, not that the encoder's noise did. Returns None when
        the batch doesn't support the tensor ops (e.g. a plain test sentinel),
        so the caller can fall back to even spacing."""
        try:
            step_h = max(1, int(frames.shape[1]) // cls._SCORE_SIDE)
            step_w = max(1, int(frames.shape[2]) // cls._SCORE_SIDE)
            # Stride FIRST: plain slicing is a view, so only the coarse
            # thumbnails of the candidates are copied — picking the candidates
            # first would copy up to _MAX_CANDIDATES full-resolution frames.
            small = frames[:, ::step_h, ::step_w, :3][list(indices)].float()
            diff = (small[1:] - small[:-1]).abs().mean(dim=(1, 2, 3))
            return [0.0] + [float(v) for v in diff]
        except Exception:
            return None

    @staticmethod
    def _select_by_change(scores, count):
        """Choose `count` candidate positions: both ends, then wherever the
        picture moved most. The first and last candidate are never given up — a
        clip is judged by where it starts and where it ends.

        Equal scores are broken by distance from what is already chosen. Real
        footage never ties (sensor noise alone moves the number), but a
        synthetic or perfectly still clip otherwise spends its whole budget on
        the first few frames, which reads as a long dwell that never happened."""
        total = len(scores)
        if total <= count:
            return list(range(total))
        if count <= 1:
            return [0] if total else []
        chosen = [0, total - 1]
        while len(chosen) < count:
            rest = [p for p in range(1, total - 1) if p not in chosen]
            if not rest:
                break
            chosen.append(max(
                rest,
                key=lambda p: (
                    scores[p], min(abs(p - c) for c in chosen), -p,
                ),
            ))
        return sorted(chosen)

    @classmethod
    def _select_frame_indices(cls, frames, max_frames, fps=None):
        """Which frames of an IMAGE batch to send to the model (at most
        max_frames). Returns None when `frames` isn't an indexable batch."""
        try:
            n = int(frames.shape[0])
        except Exception:
            return None
        try:
            m = max(1, int(max_frames))
        except Exception:
            m = 8
        if n <= m:
            return list(range(n))

        # Deliberately more candidates than the budget: with one candidate per
        # budgeted frame there is no choice left to make and the selection
        # degrades to even spacing.
        candidates = cls._candidate_indices(n, fps, m * cls._CANDIDATE_FACTOR)
        if not candidates:
            candidates = list(range(n))
        if len(candidates) <= m:
            return candidates

        scores = cls._change_scores(frames, candidates)
        if scores is not None and len(scores) == len(candidates):
            return [candidates[p] for p in cls._select_by_change(scores, m)]

        # Scoring unavailable (no tensor ops): thin the candidates evenly.
        stride = len(candidates) / float(m)
        picked = [
            candidates[min(len(candidates) - 1, int(i * stride))]
            for i in range(m)
        ]
        picked[-1] = candidates[-1]
        return sorted(set(picked))

    @staticmethod
    def _take_frames(frames, indices):
        """frames[indices] — the whole batch when nothing was dropped (avoids a
        pointless copy) or when it can't be indexed."""
        try:
            if len(indices) >= int(frames.shape[0]):
                return frames
        except Exception:
            pass
        try:
            return frames[list(indices)]
        except Exception:
            return frames

    @staticmethod
    def _frame_times(indices, fps):
        """The second each selected frame sits at, or [] when the frame rate is
        unknown (a bare IMAGE batch carries no timeline)."""
        try:
            rate = float(fps)
        except (TypeError, ValueError):
            return []
        if rate <= 0:
            return []
        return [i / rate for i in indices]

    @classmethod
    def _sample_frames(cls, video, max_frames, fps=None):
        """At most max_frames frames of an IMAGE batch tensor (shape
        [frames, H, W, C]), chosen by _select_frame_indices. Caps VRAM/context
        before the frames reach the model. Defensive: returns the input
        unchanged if it isn't an indexable batch."""
        indices = cls._select_frame_indices(video, max_frames, fps)
        if indices is None:
            return video
        return cls._take_frames(video, indices)

    @staticmethod
    def _frame_note(count, times):
        """One line telling the model how the attached frames were sampled.

        The selection is deliberately uneven, so the model has to be told:
        otherwise a held shot followed by a cut reads as steady motion, and the
        described speed is wrong. Timestamps are stated when the frame rate is
        known (a VIDEO input); a bare IMAGE batch has no timeline."""
        if count <= 0:
            return ""
        if times:
            stamps = " / ".join("{:.1f}s".format(float(t)) for t in times)
            return (
                "The video is provided as {n} frames sampled from the clip at "
                "{s}. The spacing is uneven — more frames are taken where the "
                "picture changes — so read the timestamps rather than assuming "
                "a constant interval.".format(n=count, s=stamps)
            )
        return (
            "The video is provided as {n} frames sampled from the clip, "
            "unevenly — more frames are taken where the picture changes — so "
            "do not assume a constant interval between them.".format(n=count)
        )

    @classmethod
    def _tokenize_visual(cls, clip, prompt, key, media):
        """Tokenize with a single visual kwarg (`image` or `video`), with a
        TypeError fallback to a minimal signature for older ComfyUI builds."""
        kwargs = {key: media}
        try:
            return clip.tokenize(
                prompt, skip_template=False, min_length=1, thinking=False,
                **kwargs,
            )
        except TypeError:
            return clip.tokenize(prompt, **kwargs)

    @classmethod
    def _generate(cls, clip, prompt, image, video, max_length):
        """Run Gemma generation, passing the visual input to the multimodal
        tokenizer when present. Video (an IMAGE batch of frames) is sent through
        the tokenizer's native video= path when the tokenizer supports it
        (Gemma4), otherwise as image= (Qwen3-VL splits the batch into per-frame
        stills). Video takes precedence over a still image when both are wired.
        Each call has a TypeError fallback to a minimal signature for older
        ComfyUI builds."""
        if video is not None:
            key = "video" if cls._tokenizer_accepts(clip, "video") else "image"
            tokens = cls._tokenize_visual(clip, prompt, key, video)
        elif image is not None:
            tokens = cls._tokenize_visual(clip, prompt, "image", image)
        else:
            try:
                tokens = clip.tokenize(
                    prompt, skip_template=False, min_length=1, thinking=False,
                )
            except TypeError:
                tokens = clip.tokenize(prompt)

        generated_ids = _ppf_generate_ids(clip, tokens, max_length)

        out = clip.decode(generated_ids)
        return _ppf_strip_reasoning(out if isinstance(out, str) else str(out))

    # --- Error reporting -----------------------------------------------------
    # Failures stop the job (they are no longer written into the output text),
    # but a bare TypeError from deep inside a tokenizer tells the user nothing
    # about WHY. _fail() re-raises with the stage and the likely cause spelled
    # out, so the common setup mistakes are self-diagnosing:
    #   * a CLIP that cannot generate text at all (wrong CLIPLoader type)
    #   * a text-only model fed an image/video (not a vision model)
    #   * ComfyUI too old for the generation / Qwen VL APIs
    #   * out of VRAM
    _STAGE_LABELS = {
        "video": "動画フレームの取り出し / video frame extraction",
        "request": "プロンプトの組み立て / request building",
        "generate": "推論の実行 / generation",
        "parse": "出力の解析 / output parsing",
    }

    _HINT_NO_VISION = (
        "接続された CLIP は画像・動画の入力に対応していません"
        "（vision非対応のテキスト専用モデル）。`CLIPLoader` で vision 対応の"
        " Gemma4 か Qwen系（Qwen3-VL / Qwen3.5・3.6・3.8）を読み込むか、"
        "`image` / `video` の接続を外して指示テキストのみで実行してください。\n"
        "EN: The connected CLIP does not accept image/video input (text-only "
        "model). Load a vision-capable Gemma4 or a Qwen (Qwen3-VL / Qwen3.5, 3.6, 3.8) "
        "with CLIPLoader, or disconnect the image/video input."
    )
    _HINT_NOT_GENERATIVE = (
        "接続された CLIP にテキスト生成機能がありません。"
        "`CLIPLoader` で Gemma4（type `gemma4`）か Qwen系（Qwen3-VL / Qwen3.5・3.6・3.8）を読み込んでいるか"
        "確認してください。SD / SDXL / FLUX 用の通常の CLIP ・ T5 では"
        "動作しません。テキスト生成 API 自体に ComfyUI v0.21.0 以降が必要です。\n"
        "EN: The connected CLIP has no text-generation capability. Check that "
        "the CLIPLoader loads a Gemma4 (type `gemma4`) or a Qwen (Qwen3-VL / Qwen3.5, 3.6, 3.8); ordinary SD/SDXL/FLUX "
        "CLIP or T5 encoders will not work. The generation API itself requires "
        "ComfyUI v0.21.0 or later."
    )
    _HINT_OOM = (
        "VRAM不足の可能性があります。`max_frames` を減らす、"
        "入力画像・動画の解像度を下げる、"
        "他のモデルをアンロードしてから再実行してください。\n"
        "EN: Likely out of VRAM. Lower `max_frames`, use a smaller image/video, "
        "or unload other models before running again."
    )
    _HINT_SHAPE = (
        "モデルと入力の形が合っていません。vision非対応のモデルに"
        "画像を渡しているか、このノードが想定していないモデル形式の"
        "可能性があります。`CLIPLoader` の type と、モデルが vision 対応版かを"
        "確認してください。\n"
        "EN: Model/input shape mismatch - most often an image fed to a "
        "non-vision model, or a model layout this node does not support. Check "
        "the CLIPLoader type and that the model is the vision-capable variant."
    )
    _HINT_VIDEO = (
        "動画の読み込み・デコードに失敗しました。`video` には "
        "ComfyUI標準 `Load Video` の VIDEO 出力か、VHS系ローダの IMAGE"
        "（フレームバッチ）出力を接続してください。"
        "長い動画は全フレームを展開するため、`Trim Video` などで"
        "短くしてから接続してください。\n"
        "EN: Could not read/decode the video. Wire either the VIDEO output of "
        "core `Load Video` or an IMAGE frame batch from a VHS-style loader. "
        "Long clips are materialized in full - trim them first."
    )
    _HINT_GENERIC = (
        "よくある原因: (1) `CLIPLoader` の type が `gemma4` 以外、または"
        " vision非対応のモデル、(2) ComfyUI が古い（テキスト生成は"
        " v0.21.0以降、Qwen3-VL は v0.26.0以降が必要）、(3) VRAM不足。\n"
        "EN: Common causes: (1) the CLIPLoader type is not `gemma4` / the model "
        "is not vision-capable, (2) ComfyUI is too old (generation needs "
        "v0.21.0+, Qwen3-VL needs v0.26.0+), (3) out of VRAM."
    )

    @classmethod
    def _error_hint(cls, exc, stage):
        """Best-guess cause for an exception raised while running this node."""
        low = str(exc).lower()
        name = type(exc).__name__.lower()

        # The message of this one already is the cause.
        if isinstance(exc, _PPFReasoningCutOff):
            return str(exc)

        # A tokenizer with no image=/video= parameter: a text-only model.
        if "unexpected keyword argument" in low and (
            "image" in low or "video" in low
        ):
            return cls._HINT_NO_VISION
        # clip.generate / clip.tokenize / clip.decode missing entirely.
        if isinstance(exc, AttributeError) and (
            "generate" in low or "tokenize" in low or "decode" in low
        ):
            return cls._HINT_NOT_GENERATIVE
        if "out of memory" in low or "outofmemory" in name:
            return cls._HINT_OOM
        if any(k in low for k in (
            "size of tensor", "shapes cannot be", "mat1 and mat2",
            "expected size", "dimension out of range", "must match",
        )):
            return cls._HINT_SHAPE
        if stage == "video":
            return cls._HINT_VIDEO
        return cls._HINT_GENERIC

    @classmethod
    def _fail(cls, exc, stage):
        """Always raises: the original error, annotated with a likely cause."""
        label = cls._STAGE_LABELS.get(stage, stage)
        raise RuntimeError(
            "[Gemma Image Prompt] 失敗しました / failed"
            "（段階 / stage: {label}）\n"
            "原因の可能性 / likely cause: {hint}\n"
            "元のエラー / original error: {kind}: {msg}".format(
                label=label,
                hint=cls._error_hint(exc, stage),
                kind=type(exc).__name__,
                msg=exc,
            )
        ) from exc

    @classmethod
    def _check_clip(cls, clip, needs_vision):
        """Fail early, with a clear reason, on a CLIP this node cannot drive.

        Catching it here (rather than letting an AttributeError surface from
        somewhere inside the tokenizer) is what turns a wrong CLIPLoader type
        from a cryptic traceback into an actionable message."""
        missing = [
            name for name in ("tokenize", "generate", "decode")
            if not callable(getattr(clip, name, None))
        ]
        if missing:
            raise RuntimeError(
                "[Gemma Image Prompt] この CLIP では実行できません / "
                "unusable CLIP (missing: {miss}).\n"
                "原因の可能性 / likely cause: {hint}".format(
                    miss=", ".join(missing), hint=cls._HINT_NOT_GENERATIVE,
                )
            )
        # A vision input is wired: check the tokenizer can take one at all.
        if needs_vision and not (
            cls._tokenizer_accepts(clip, "image")
            or cls._tokenizer_accepts(clip, "images")
            or cls._tokenizer_accepts(clip, "video")
            or cls._tokenizer_takes_kwargs(clip)
        ):
            raise RuntimeError(
                "[Gemma Image Prompt] 画像・動画を受け取れない CLIP です / "
                "this CLIP cannot take an image or video.\n"
                "原因の可能性 / likely cause: " + cls._HINT_NO_VISION
            )

    @staticmethod
    def _tokenizer_takes_kwargs(clip):
        """True if the tokenizer has a **kwargs catch-all, i.e. the signature
        cannot tell us whether it understands a visual input (Qwen3-VL).
        Treated as "might work" so a model that actually runs is never blocked.
        Also true when the signature is unavailable - never block on a guess."""
        try:
            import inspect
            fn = clip.tokenizer.tokenize_with_weights
            return any(
                param.kind is inspect.Parameter.VAR_KEYWORD
                for param in inspect.signature(fn).parameters.values()
            )
        except Exception:
            return True

    @staticmethod
    def _unload_models():
        """Free the session's models from VRAM (best effort)."""
        try:
            import comfy.model_management as mm
            mm.unload_all_models()
            mm.soft_empty_cache()
        except Exception:
            pass

    @classmethod
    def _output(cls, positive, negative):
        ui = {"positive": [positive], "negative": [negative]}
        if V3_AVAILABLE:
            return io.NodeOutput(positive, negative, ui=ui)
        return {"ui": ui, "result": (positive, negative)}

    @classmethod
    def execute(cls, clip, image=None, instruction="",
                output_format="Natural language", target_model="FLUX",
                detail_mode="Keep as instructed", max_length=512,
                unload_after=False, prompt_mode="Generate (recreate image)",
                video=None, max_frames=8):
        image_present = image is not None
        video_present = video is not None
        instr = instruction if isinstance(instruction, str) else ""

        # Nothing to work with: no image, no video AND no instruction text.
        if not image_present and not video_present and not instr.strip():
            return cls._output("", "")

        # Wrong CLIPLoader type / text-only model: say so before touching it.
        cls._check_clip(clip, image_present or video_present)

        stage = "video"
        try:
            # Frame selection first: the chosen frames are not evenly spaced, so
            # the request has to state how many there are and where they sit.
            frames, fps = (
                cls._extract_video(video) if video_present else (None, None)
            )
            sampled_video, frame_times, frame_count = None, [], 0
            if frames is not None:
                indices = cls._select_frame_indices(frames, max_frames, fps)
                if indices is None:
                    sampled_video = frames
                else:
                    sampled_video = cls._take_frames(frames, indices)
                    frame_times = cls._frame_times(indices, fps)
                    frame_count = len(indices)

            stage = "request"
            request = cls._build_request(
                instr, image_present, output_format, target_model, detail_mode,
                prompt_mode, video_present=video_present,
                frame_note=cls._frame_note(frame_count, frame_times),
            )

            stage = "generate"
            raw = cls._generate(
                clip, request,
                image if image_present else None,
                sampled_video, max_length,
            )

            stage = "parse"
            positive, negative = cls._parse_pos_neg(raw)
        except Exception as e:
            # Errors are NOT swallowed into the output text any more: they
            # propagate so the job stops and ComfyUI shows the real traceback.
            # Still honor unload_after so VRAM is released on the way out.
            if unload_after:
                cls._unload_models()
            cls._fail(e, stage)

        if unload_after:
            cls._unload_models()

        return cls._output(positive, negative)


# ---------------------------------------------------------------------------
# PlamoTranslate-F — local translation with pfnet/plamo-3-translate-0.8b.
#
# The model is a translation-only LLM that runs through plain `transformers`
# (no CLIPLoader). It is downloaded automatically into
# ComfyUI/models/LLM/plamo-3-translate-0.8b on first use (pinned revision), kept
# loaded between runs, and translated with greedy decoding via the repo's own
# chat template (PFML3 prompt format).
#
# The checkpoint ships its own Python code (modeling_plamo.py /
# tokenization_plamo.py). We load those two files ourselves with importlib
# instead of AutoModel(trust_remote_code=True) for two reasons:
#   * the tokenizer does `from numba import njit` unconditionally, and
#     transformers' remote-code loader refuses the file when numba is missing
#     or fails to import (numba is pinned to a NumPy range and breaks easily).
#     We substitute a no-op `njit` + plain dict when numba is unusable — the
#     tokenizer is then pure Python, which is still fast enough for prompts
#     (hundreds of tokens in a few milliseconds).
#   * the revision is pinned (_PLAMO_REVISION), so the code we execute is a
#     known file, not whatever the hub serves today.
# ---------------------------------------------------------------------------

_PLAMO_REPO_ID = "pfnet/plamo-3-translate-0.8b"
# Pinned commit of the Hugging Face repo. Bump deliberately: it changes the
# weights AND the Python code that gets executed.
_PLAMO_REVISION = "8b4d42855622093e610ba9b90c2d2b59f8d5c15d"
_PLAMO_DIR_NAME = "plamo-3-translate-0.8b"
# Files the node needs. Everything else in the repo (figures, READMEs) is
# skipped; "figures/*" alone is several MB of images.
_PLAMO_REQUIRED_FILES = (
    "config.json",
    "generation_config.json",
    "model.safetensors",
    "modeling_plamo.py",
    "tokenization_plamo.py",
    "tokenizer.jsonl",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "chat_template.jinja",
)
_PLAMO_DOWNLOAD_PATTERNS = list(_PLAMO_REQUIRED_FILES) + ["LICENSE*"]

# UI language label -> PFML3 language code (the chat template's target_lang).
_PLAMO_TARGET_LANGS = {
    "Japanese": "ja",
    "English": "en",
    "Chinese (Simplified)": "zh-hans",
    "Chinese (Traditional)": "zh-hant",
}
_PLAMO_TARGET_OPTIONS = list(_PLAMO_TARGET_LANGS.keys())

_PLAMO_D_TAG_OPTIONS = ["Exclude and restore", "Remove", "Translate as text"]
_PLAMO_FORM_OPTIONS = ["Default", "Polite (です・ます)", "Plain (だ・である)"]
_PLAMO_DEVICE_OPTIONS = ["auto", "cpu"]

# <d> ... </d> blocks (Minimax H3 style "detail" spans). DOTALL so a block may
# span lines; non-greedy so neighbouring blocks stay separate.
_PLAMO_D_TAG_RE = re.compile(r"<d>.*?</d>", re.IGNORECASE | re.DOTALL)
# Reserved PFML tokens must not appear in the prompt (the chat template raises).
_PLAMO_RESERVED_RE = re.compile(r"<\|plamo:")
# Approximate VRAM the bf16 model + activations need; passed to ComfyUI's
# free_memory so it evicts its own models first instead of letting us OOM.
_PLAMO_VRAM_BYTES = 2_500_000_000

_PLAMO_INSTALL_HINT = (
    "`transformers` と `huggingface_hub` が ComfyUI の Python 環境に必要です"
    "（ComfyUI 本体の依存関係に含まれているはずです）。"
    "\nEN: `transformers` and `huggingface_hub` must be installed in ComfyUI's "
    "Python environment (both are ComfyUI core dependencies)."
)


class _PlamoLRU:
    """Tiny in-memory LRU: (settings + source text) -> translation. Lives only
    for the ComfyUI process; nothing is written to disk."""

    def __init__(self, capacity=64):
        from collections import OrderedDict
        self.capacity = int(capacity)
        self._data = OrderedDict()

    @staticmethod
    def key(*parts):
        return json.dumps(parts, ensure_ascii=False, sort_keys=True)

    def get(self, key):
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def put(self, key, value):
        self._data[key] = value
        self._data.move_to_end(key)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def clear(self):
        self._data.clear()

    def __len__(self):
        return len(self._data)


def _plamo_models_dir():
    """ComfyUI/models/LLM (via folder_paths), else a models/ dir next to this
    file (standalone / tests)."""
    try:
        import folder_paths
        base = folder_paths.models_dir
    except Exception:
        base = os.path.join(os.path.dirname(os.path.realpath(__file__)), "models")
    return os.path.join(base, "LLM")


def _plamo_model_dir():
    return os.path.join(_plamo_models_dir(), _PLAMO_DIR_NAME)


def _plamo_is_complete(model_dir):
    return all(
        os.path.isfile(os.path.join(model_dir, f)) for f in _PLAMO_REQUIRED_FILES
    )


_PLAMO_HTTP_LOGGERS = ("httpx", "httpx2", "httpcore")


class _plamo_quiet_http_logs:
    """Context manager: raise the HTTP client loggers to WARNING while the
    download runs, then restore their previous levels."""

    def __enter__(self):
        import logging
        self._saved = []
        for name in _PLAMO_HTTP_LOGGERS:
            logger = logging.getLogger(name)
            self._saved.append((logger, logger.level))
            if logger.getEffectiveLevel() < logging.WARNING:
                logger.setLevel(logging.WARNING)
        return self

    def __exit__(self, *exc):
        for logger, level in self._saved:
            logger.setLevel(level)
        return False


def _plamo_ensure_model(model_dir=None):
    """Return the local model directory, downloading it on first use.

    A directory that already holds every required file is used as-is without
    touching the network (so the node keeps working offline and with a
    manually placed copy)."""
    model_dir = model_dir or _plamo_model_dir()
    if _plamo_is_complete(model_dir):
        return model_dir
    try:
        from huggingface_hub import snapshot_download
    except ImportError as e:
        raise RuntimeError(
            "[PlamoTranslate-F] huggingface_hub を読み込めません / cannot import "
            f"huggingface_hub: {e}\n{_PLAMO_INSTALL_HINT}"
        ) from e
    os.makedirs(model_dir, exist_ok=True)
    print(
        f"[PlamoTranslate-F] Downloading {_PLAMO_REPO_ID}@{_PLAMO_REVISION[:7]} "
        f"(about 1.8 GB) to {model_dir} ..."
    )
    try:
        # huggingface_hub's HTTP client (httpx / its vendored httpx2) logs
        # every request at INFO ("HTTP Request: HEAD ..."), which ComfyUI's
        # console shows. The progress bars are enough; hush those loggers
        # for the duration of the download only.
        with _plamo_quiet_http_logs():
            snapshot_download(
                repo_id=_PLAMO_REPO_ID,
                revision=_PLAMO_REVISION,
                local_dir=model_dir,
                allow_patterns=_PLAMO_DOWNLOAD_PATTERNS,
            )
    except Exception as e:
        raise RuntimeError(
            "[PlamoTranslate-F] モデルのダウンロードに失敗しました。ネットワーク接続と"
            f"空き容量（約 2 GB）を確認してください。保存先: {model_dir}\n"
            "EN: model download failed. Check the network connection and free "
            f"disk space (about 2 GB). Target: {model_dir}\n"
            f"元のエラー / original error: {type(e).__name__}: {e}"
        ) from e
    if not _plamo_is_complete(model_dir):
        missing = [f for f in _PLAMO_REQUIRED_FILES
                   if not os.path.isfile(os.path.join(model_dir, f))]
        raise RuntimeError(
            f"[PlamoTranslate-F] ダウンロード後もファイルが不足しています / files still "
            f"missing after download: {missing} (in {model_dir})"
        )
    print("[PlamoTranslate-F] Download complete.")
    return model_dir


def _plamo_numba_usable():
    try:
        import numba  # noqa: F401
        return True
    except Exception:
        return False


def _plamo_numba_stub_modules():
    """Fake `numba` package: `njit` returns the function unchanged and
    `numba.typed.Dict.empty()` is a plain dict, so the tokenizer's Viterbi
    encoder simply runs as ordinary Python."""
    import types as _types

    def njit(func=None, **_kwargs):
        if callable(func):
            return func
        return lambda f: f

    numba = _types.ModuleType("numba")
    numba.njit = njit
    core = _types.ModuleType("numba.core")
    ctypes_ = _types.ModuleType("numba.core.types")
    ctypes_.int64 = "int64"
    ctypes_.int32 = "int32"
    core.types = ctypes_
    typed = _types.ModuleType("numba.typed")

    class Dict(dict):
        @staticmethod
        def empty(key_type=None, value_type=None):
            return Dict()

    typed.Dict = Dict
    numba.core = core
    numba.typed = typed
    return {
        "numba": numba,
        "numba.core": core,
        "numba.core.types": ctypes_,
        "numba.typed": typed,
    }


def _plamo_import_file(module_name, path, numba_stub=False):
    """Import a .py file from the model directory as `module_name`. With
    numba_stub=True the fake numba package is visible ONLY while the file's
    top-level code runs; sys.modules is restored afterwards so other packages
    that import numba later see the real state."""
    import importlib.util
    import sys

    stubs = _plamo_numba_stub_modules() if numba_stub else {}
    saved = {name: sys.modules.get(name) for name in stubs}
    sys.modules.update(stubs)
    try:
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    return module


def _plamo_patch_cache_kwarg(model_cls):
    """Make the checkpoint's `prepare_inputs_for_generation` accept the KV cache
    under either name.

    transformers renamed the generation cache argument from `past_key_values`
    to `cache` (seen with 5.27; 5.22 still used the old name). The pinned
    modeling_plamo.py only reads `past_key_values`, so with the new name the
    cache was silently dropped: every step after the first ran on the last
    token alone and the output degenerated into one repeated word
    ("FastFastFast…") until max_new_tokens ran out.
    """
    import functools

    original = model_cls.prepare_inputs_for_generation
    if getattr(original, "_ppf_cache_kwarg", False):
        return

    @functools.wraps(original)  # generate() validates kwargs against the signature
    def prepare_inputs_for_generation(self, input_ids, past_key_values=None, **kwargs):
        cache = kwargs.pop("cache", None)
        if past_key_values is None:
            past_key_values = cache
        return original(self, input_ids, past_key_values=past_key_values, **kwargs)

    prepare_inputs_for_generation._ppf_cache_kwarg = True
    model_cls.prepare_inputs_for_generation = prepare_inputs_for_generation


class _PlamoRuntime:
    """The loaded tokenizer + model, shared by every PlamoTranslate-F node in
    the process. Created lazily by _plamo_get_runtime()."""

    def __init__(self, model_dir, device_choice="auto"):
        import torch

        self.model_dir = model_dir
        self.device = self._pick_device(device_choice)
        # bf16 on GPU (the checkpoint's native dtype); fp32 on CPU, where bf16
        # matmuls are slow or unsupported.
        self.dtype = torch.float32 if self.device.type == "cpu" else torch.bfloat16

        use_stub = not _plamo_numba_usable()
        if use_stub:
            print("[PlamoTranslate-F] numba unavailable - tokenizer runs in pure Python.")
        tok_mod = _plamo_import_file(
            "ppf_plamo_tokenization",
            os.path.join(model_dir, "tokenization_plamo.py"),
            numba_stub=use_stub,
        )
        model_mod = _plamo_import_file(
            "ppf_plamo_modeling", os.path.join(model_dir, "modeling_plamo.py")
        )
        _plamo_patch_cache_kwarg(model_mod.Plamo3ForCausalLM)

        self.tokenizer = tok_mod.Plamo3Tokenizer.from_pretrained(model_dir)
        config = model_mod.Plamo3Config.from_pretrained(model_dir)
        try:
            model = model_mod.Plamo3ForCausalLM.from_pretrained(
                model_dir, config=config, dtype=self.dtype
            )
        except TypeError:
            # transformers < 4.56 spells the argument torch_dtype.
            model = model_mod.Plamo3ForCausalLM.from_pretrained(
                model_dir, config=config, torch_dtype=self.dtype
            )
        self.model = model.to(device=self.device, dtype=self.dtype).eval()

        # Stop on <|plamo:bos|> (1) or <|plamo:tag|> (16) — the model emits one
        # of them right after the translation. generation_config.json already
        # lists both; stating them here keeps behaviour fixed across
        # transformers versions.
        eos = [self.tokenizer.convert_tokens_to_ids("<|plamo:bos|>")]
        tag_id = self.tokenizer.convert_tokens_to_ids("<|plamo:tag|>")
        if isinstance(tag_id, int) and tag_id >= 0:
            eos.append(tag_id)
        self.eos_token_ids = eos
        pad = self.tokenizer.pad_token_id
        self.pad_token_id = pad if isinstance(pad, int) else eos[0]

    @staticmethod
    def _pick_device(choice):
        import torch

        if str(choice).lower() == "cpu":
            return torch.device("cpu")
        try:
            import comfy.model_management as mm
            return mm.get_torch_device()
        except Exception:
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def translate(self, text, target_lang, form=None, max_new_tokens=512):
        """Translate ONE text (already non-blank). Returns the decoded string."""
        import torch

        kwargs = {"target_lang": target_lang}
        if form:
            kwargs["form"] = form
        enc = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": text}],
            add_generation_prompt=True,
            return_dict=True,
            return_tensors="pt",
            **kwargs,
        )
        enc = {k: v.to(self.device) for k, v in enc.items()}
        with torch.no_grad():
            out = self.model.generate(
                **enc,
                do_sample=False,
                max_new_tokens=int(max_new_tokens),
                eos_token_id=self.eos_token_ids,
                pad_token_id=self.pad_token_id,
            )
        generated = out[0, enc["input_ids"].shape[1]:]
        return self.tokenizer.decode(generated, skip_special_tokens=True)

    def unload(self):
        self.model = None
        self.tokenizer = None


_PLAMO_RUNTIME = None
_PLAMO_LOCK = None
_PLAMO_CACHE = _PlamoLRU(64)


def _plamo_lock():
    global _PLAMO_LOCK
    if _PLAMO_LOCK is None:
        import threading
        _PLAMO_LOCK = threading.Lock()
    return _PLAMO_LOCK


# Packages whose metadata transformers reads while importing / loading. A
# leftover `<name>-<version>.dist-info` folder WITHOUT a METADATA file (what an
# interrupted pip upgrade leaves behind) can be found before the real one, and
# the package then reports "no version": transformers raises
# "Unable to compare versions for numpy>=1.17: need=1.17 found=None", or decides
# "PyTorch was not found" although torch imports fine.
_PLAMO_METADATA_PACKAGES = (
    "numpy", "torch", "transformers", "tokenizers", "safetensors",
    "huggingface_hub", "packaging", "regex", "pyyaml", "requests", "tqdm",
    "filelock",
)


def _plamo_broken_dist_info(packages=_PLAMO_METADATA_PACKAGES, search_paths=None):
    """Paths of `*.dist-info` folders of ``packages`` that have no METADATA
    file. Never raises; returns [] when nothing is wrong."""
    import sys
    wanted = {p.lower().replace("-", "_") for p in packages}
    found = []
    seen = set()
    for base in (sys.path if search_paths is None else search_paths):
        try:
            if not base or not os.path.isdir(base):
                continue
            real = os.path.normcase(os.path.realpath(base))
            if real in seen:
                continue
            seen.add(real)
            for entry in os.listdir(base):
                if not entry.lower().endswith(".dist-info"):
                    continue
                name = entry.split("-", 1)[0].lower().replace(".", "_")
                if name not in wanted:
                    continue
                path = os.path.join(base, entry)
                if os.path.isdir(path) and not os.path.isfile(os.path.join(path, "METADATA")):
                    found.append(path)
        except Exception:
            continue
    return found


def _plamo_env_hint(exc=None):
    """Bilingual "likely cause" text for a broken Python environment, or ""
    when nothing points that way. Leads with a newline so it can be appended."""
    broken = _plamo_broken_dist_info()
    msg = str(exc).lower() if exc is not None else ""
    version_check = "unable to compare versions" in msg or "found=none" in msg
    if not broken and not version_check:
        return ""
    lines = [
        "",
        "原因の可能性 / likely cause: Python パッケージのメタデータが壊れています"
        "(pip の入れ替えが途中で失敗した残骸)。パッケージ本体が壊れているとは限りません / "
        "broken package metadata left behind by an interrupted pip install - the "
        "package itself may be fine.",
    ]
    if broken:
        lines.append(
            "次のフォルダーには METADATA がありません。削除してから ComfyUI を再起動してください / "
            "these folders have no METADATA file; delete them, then restart ComfyUI:"
        )
        lines.extend(f"  {p}" for p in broken)
        lines.append(
            "直らない場合 / if that does not help: "
            "`python -m pip install --force-reinstall --no-deps <package>==<version>`"
        )
    else:
        lines.append(
            "エラーに出ているパッケージを入れ直してください / reinstall the package named "
            "in the error: `python -m pip install --force-reinstall --no-deps "
            "<package>==<version>` (ComfyUI の Python で / with ComfyUI's Python), "
            "then restart ComfyUI."
        )
    return "\n".join(lines)


def _plamo_get_runtime(device_choice="auto"):
    """Return the shared runtime, loading the model on first use (or after an
    unload / device change). Asks ComfyUI to free VRAM for it first."""
    global _PLAMO_RUNTIME
    rt = _PLAMO_RUNTIME
    if rt is not None and rt.model is not None:
        wants_cpu = str(device_choice).lower() == "cpu"
        if wants_cpu == (rt.device.type == "cpu"):
            return rt
        _plamo_unload_runtime()
    try:
        import transformers  # noqa: F401
        import torch  # noqa: F401
    except ImportError as e:
        raise RuntimeError(
            f"[PlamoTranslate-F] 必要なライブラリがありません / missing library: {e}\n"
            f"{_PLAMO_INSTALL_HINT}{_plamo_env_hint(e)}"
        ) from e
    except Exception as e:
        # Not an ImportError: the library is there but refuses to start —
        # typically transformers' dependency check reading a broken
        # `*.dist-info` folder ("need=1.17 found=None").
        raise RuntimeError(
            "[PlamoTranslate-F] ライブラリの読み込みに失敗しました / failed to import "
            f"a required library.{_plamo_env_hint(e)}\n"
            f"元のエラー / original error: {type(e).__name__}: {e}"
        ) from e
    model_dir = _plamo_ensure_model()
    if str(device_choice).lower() != "cpu":
        try:
            import comfy.model_management as mm
            mm.free_memory(_PLAMO_VRAM_BYTES, mm.get_torch_device())
        except Exception:
            pass
    print(f"[PlamoTranslate-F] Loading model from {model_dir} ...")
    try:
        rt = _PlamoRuntime(model_dir, device_choice)
    except Exception as e:
        hint = ""
        msg = str(e).lower()
        if "out of memory" in msg or type(e).__name__ == "OutOfMemoryError":
            hint = (
                "\n原因の可能性 / likely cause: VRAM 不足です。`device` を `cpu` にするか、"
                "他のモデルをアンロードしてください / out of VRAM - set `device` to "
                "`cpu` or unload other models."
            )
        else:
            hint = _plamo_env_hint(e)
        raise RuntimeError(
            "[PlamoTranslate-F] モデルの読み込みに失敗しました / failed to load the "
            f"model ({model_dir}).{hint}\n元のエラー / original error: "
            f"{type(e).__name__}: {e}"
        ) from e
    _PLAMO_RUNTIME = rt
    print(f"[PlamoTranslate-F] Model ready on {rt.device} ({rt.dtype}).")
    return rt


def _plamo_unload_runtime():
    """Drop the model and return its VRAM. The LRU cache is kept."""
    global _PLAMO_RUNTIME
    rt = _PLAMO_RUNTIME
    _PLAMO_RUNTIME = None
    if rt is not None:
        try:
            rt.unload()
        except Exception:
            pass
    import gc
    gc.collect()
    try:
        import comfy.model_management as mm
        mm.soft_empty_cache()
    except Exception:
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass


class PlamoTranslate_F(BaseNodeClass):
    """Translate text locally with pfnet/plamo-3-translate-0.8b (transformers).

    No CLIPLoader is needed: the model is downloaded automatically on first use
    (into ComfyUI/models/LLM/plamo-3-translate-0.8b, pinned revision) and kept
    loaded between runs. Translation happens during graph execution, like
    Gemma Translate; the result is returned on ``translated`` and pushed to the
    node's display field via the ``ui`` payload.

    Options: target language (Japanese / English / Chinese simplified or
    traditional — the source language is auto-detected by the model), how to
    treat ``<d>...</d>`` blocks (translate the text around them and put the
    blocks back verbatim / drop them / translate everything), the Japanese
    politeness form, an in-memory result cache, and ``unload_after``.
    """

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="PlamoTranslate_F",
                display_name="PlamoTranslate-F",
                category="Prompt Palette-F",
                inputs=[
                    io.String.Input("text", multiline=True, default=""),
                    io.Combo.Input(
                        "target_language",
                        options=_PLAMO_TARGET_OPTIONS,
                        default="English",
                    ),
                    io.Combo.Input(
                        "d_tag_mode",
                        options=_PLAMO_D_TAG_OPTIONS,
                        default=_PLAMO_D_TAG_OPTIONS[0],
                        optional=True,
                    ),
                    io.Combo.Input(
                        "japanese_form",
                        options=_PLAMO_FORM_OPTIONS,
                        default=_PLAMO_FORM_OPTIONS[0],
                        optional=True,
                    ),
                    io.Int.Input("max_new_tokens", default=512, min=1, max=4096, optional=True),
                    io.Boolean.Input("use_cache", default=True, optional=True),
                    io.Boolean.Input("unload_after", default=False, optional=True),
                    io.Combo.Input(
                        "device",
                        options=_PLAMO_DEVICE_OPTIONS,
                        default="auto",
                        optional=True,
                    ),
                ],
                outputs=[
                    io.String.Output(display_name="source"),
                    io.String.Output(display_name="translated"),
                ],
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "Source text to translate. The source language is detected automatically.",
                }),
                # Combos are declared as ("COMBO", {"options": [...]}) — see the
                # note in GemmaTranslate.INPUT_TYPES.
                "target_language": ("COMBO", {
                    "options": _PLAMO_TARGET_OPTIONS,
                    "default": "English",
                    "tooltip": "Language to translate into.",
                }),
            },
            "optional": {
                "d_tag_mode": ("COMBO", {
                    "options": _PLAMO_D_TAG_OPTIONS,
                    "default": _PLAMO_D_TAG_OPTIONS[0],
                    "tooltip": (
                        "How to treat <d>...</d> blocks (Minimax H3 style). "
                        "Exclude and restore: translate the text around them and put the blocks back untouched. "
                        "Remove: drop the blocks, translate the rest. "
                        "Translate as text: send everything to the model."
                    ),
                }),
                "japanese_form": ("COMBO", {
                    "options": _PLAMO_FORM_OPTIONS,
                    "default": _PLAMO_FORM_OPTIONS[0],
                    "tooltip": "Politeness of Japanese output (only used when the target is Japanese).",
                }),
                "max_new_tokens": ("INT", {
                    "default": 512,
                    "min": 1,
                    "max": 4096,
                    "tooltip": "Maximum number of tokens to generate per translated segment.",
                }),
                "use_cache": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Reuse the previous result when the same text was already translated with the same settings (in-memory, cleared on restart).",
                }),
                "unload_after": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Unload the translation model from VRAM after translating. It is reloaded on the next run (about 2 seconds).",
                }),
                "device": ("COMBO", {
                    "options": _PLAMO_DEVICE_OPTIONS,
                    "default": "auto",
                    "tooltip": "auto: ComfyUI's GPU (bf16, about 1.8 GB VRAM). cpu: run on the CPU in fp32 (slower, no VRAM).",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("source", "translated")
    FUNCTION = "execute"
    CATEGORY = "Prompt Palette-F"

    @staticmethod
    def _target_code(target_language):
        return _PLAMO_TARGET_LANGS.get(target_language, "en")

    @staticmethod
    def _form_code(japanese_form, target_code):
        """The chat template accepts form only together with target_lang='ja'."""
        if target_code != "ja" or not isinstance(japanese_form, str):
            return None
        lowered = japanese_form.lower()
        if lowered.startswith("polite"):
            return "polite"
        if lowered.startswith("plain"):
            return "plain"
        return None

    @staticmethod
    def _sanitize(text):
        """Neutralize reserved PFML tokens — the chat template refuses them."""
        return _PLAMO_RESERVED_RE.sub("<|plamo-", text)

    @classmethod
    def _translate_segment(cls, runtime, segment, target_code, form, max_new_tokens):
        """Translate one chunk of plain text, keeping its leading / trailing
        whitespace (newlines between <d> blocks and text must survive). Blank
        chunks pass through — the model is never called on them."""
        core = segment.strip()
        if not core:
            return segment
        lead = segment[: len(segment) - len(segment.lstrip())]
        trail = segment[len(segment.rstrip()):]
        out = runtime.translate(cls._sanitize(core), target_code, form, max_new_tokens)
        return lead + (out if isinstance(out, str) else str(out)).strip() + trail

    @classmethod
    def _translate_text(cls, runtime, text, target_code, form, max_new_tokens, d_tag_mode):
        mode = (d_tag_mode or "").lower()
        if mode.startswith("remove"):
            return cls._translate_segment(
                runtime, _PLAMO_D_TAG_RE.sub("", text), target_code, form, max_new_tokens
            )
        if mode.startswith("exclude"):
            # Translate the pieces between <d> blocks one by one; each block is
            # put back exactly where it was. Translating the outside as one
            # string with placeholders is NOT used: the model reorders them when
            # the target language's word order differs.
            pieces = []
            last = 0
            for m in _PLAMO_D_TAG_RE.finditer(text):
                pieces.append(cls._translate_segment(
                    runtime, text[last:m.start()], target_code, form, max_new_tokens
                ))
                pieces.append(m.group(0))
                last = m.end()
            pieces.append(cls._translate_segment(
                runtime, text[last:], target_code, form, max_new_tokens
            ))
            return "".join(pieces)
        return cls._translate_segment(runtime, text, target_code, form, max_new_tokens)

    @classmethod
    def _output(cls, source, translated):
        ui = {"translated": [translated]}
        if V3_AVAILABLE:
            return io.NodeOutput(source, translated, ui=ui)
        return {"ui": ui, "result": (source, translated)}

    @classmethod
    def execute(cls, text="", target_language="English",
                d_tag_mode=_PLAMO_D_TAG_OPTIONS[0], japanese_form=_PLAMO_FORM_OPTIONS[0],
                max_new_tokens=512, use_cache=True, unload_after=False, device="auto"):
        source = text if isinstance(text, str) else ""
        translated = cls.translate(
            source, target_language, d_tag_mode, japanese_form, max_new_tokens,
            use_cache, unload_after, device,
        )
        return cls._output(source, translated)

    @classmethod
    def translate(cls, text="", target_language="English",
                  d_tag_mode=_PLAMO_D_TAG_OPTIONS[0], japanese_form=_PLAMO_FORM_OPTIONS[0],
                  max_new_tokens=512, use_cache=True, unload_after=False, device="auto"):
        """Translate ``text`` and return the translation (a plain string).

        Shared by graph execution (execute) and the Live route
        (POST /promptpalette_f/plamo_translate), so both produce the same
        result and fill the same LRU cache. Raises a bilingual RuntimeError on
        failure."""
        source = text if isinstance(text, str) else ""
        if not source.strip():
            return ""

        target_code = cls._target_code(target_language)
        form = cls._form_code(japanese_form, target_code)
        key = _PlamoLRU.key(
            _PLAMO_REVISION, source, target_code, form or "", (d_tag_mode or "").lower(),
            int(max_new_tokens),
        )
        if use_cache:
            cached = _PLAMO_CACHE.get(key)
            if cached is not None:
                return cached

        with _plamo_lock():
            runtime = _plamo_get_runtime(device)
            try:
                translated = cls._translate_text(
                    runtime, source, target_code, form, max_new_tokens, d_tag_mode
                )
            except Exception as e:
                if unload_after:
                    _plamo_unload_runtime()
                if isinstance(e, RuntimeError) and str(e).startswith("[PlamoTranslate-F]"):
                    raise
                hint = ""
                msg = str(e).lower()
                if "out of memory" in msg or type(e).__name__ == "OutOfMemoryError":
                    hint = (
                        "\n原因の可能性 / likely cause: VRAM 不足です。`device` を `cpu` にするか、"
                        "テキストを短くしてください / out of VRAM - set `device` to `cpu` "
                        "or shorten the text."
                    )
                raise RuntimeError(
                    f"[PlamoTranslate-F] 翻訳に失敗しました / translation failed.{hint}\n"
                    f"元のエラー / original error: {type(e).__name__}: {e}"
                ) from e
            if unload_after:
                _plamo_unload_runtime()

        _PLAMO_CACHE.put(key, translated)
        return translated


# ---------------------------------------------------------------------------
# Live translation for PlamoTranslate-F.
#
# The model is a module-level singleton (not tied to graph execution), so the
# frontend can translate while the user types, without queueing the graph:
#   POST /promptpalette_f/plamo_translate  {text, target_language, ...}
#   POST /promptpalette_f/plamo_unload     (Live switched off + unload_after)
# Both run the blocking work in a worker thread so ComfyUI's event loop (the
# whole UI) never stalls, and both go through the same lock as execute().
# ---------------------------------------------------------------------------

def _plamo_is_loaded():
    rt = _PLAMO_RUNTIME
    return rt is not None and getattr(rt, "model", None) is not None


def _plamo_job_running():
    """True while ComfyUI is executing a prompt. Loading our model then would
    call free_memory() under the running job's feet, so Live waits instead."""
    try:
        from server import PromptServer
        queue = PromptServer.instance.prompt_queue
        return len(getattr(queue, "currently_running", {}) or {}) > 0
    except Exception:
        return False


def _plamo_live_int(value, default, low, high):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


async def _plamo_live_translate(data):
    """Body of the Live route. Returns the JSON-able response dict:
    {"translated": str} / {"busy": True} / {"error": str}. Never raises.
    ``unload_after`` is deliberately ignored here — unloading after every
    keystroke pause would reload the model each time; the frontend asks for the
    unload once, when Live is switched off."""
    if not isinstance(data, dict):
        data = {}
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return {"translated": ""}
    if not _plamo_is_loaded() and _plamo_job_running():
        return {"busy": True}

    def work():
        return PlamoTranslate_F.translate(
            text,
            data.get("target_language", "English"),
            data.get("d_tag_mode", _PLAMO_D_TAG_OPTIONS[0]),
            data.get("japanese_form", _PLAMO_FORM_OPTIONS[0]),
            _plamo_live_int(data.get("max_new_tokens"), 512, 1, 4096),
            bool(data.get("use_cache", True)),
            False,
            "cpu" if str(data.get("device", "auto")).lower() == "cpu" else "auto",
        )

    import asyncio
    try:
        translated = await asyncio.get_running_loop().run_in_executor(None, work)
    except Exception as e:
        return {"error": str(e)}
    return {"translated": translated}


async def _plamo_live_unload():
    def work():
        with _plamo_lock():
            _plamo_unload_runtime()

    import asyncio
    try:
        await asyncio.get_running_loop().run_in_executor(None, work)
    except Exception as e:
        return {"error": str(e)}
    return {"ok": True}


# ---------------------------------------------------------------------------
# Translation backend for the "Prompt Tabs + Translate" node.
#
# Exposes POST /promptpalette_f/translate so the frontend can translate on
# button click (immediately, not only at queue time). Translation is handled by
# the `googletrans` library (see requirements.txt); no API key is required.
# On failure (library missing, runtime/network error) it raises
# _PPFTranslateError with a clear, user-facing message; the route turns that
# into a JSON {"error": ...} response so the UI can show why nothing happened
# instead of silently returning an empty translation.
# ---------------------------------------------------------------------------

# Map the UI's target codes to what each backend expects.
_PPF_LANG_ALIASES = {
    "ja": "ja",
    "en": "en",
    "zh": "zh-cn",
    "zh-cn": "zh-cn",
    "zh-CN": "zh-cn",
}


class _PPFTranslateError(Exception):
    """Translation could not be performed. Carries a clear, user-facing message
    (shown by the frontend as "翻訳失敗: <message>")."""
    pass


# Shown when the googletrans library can't be imported. Kept here so the message
# is easy to find/edit; it tells the user exactly how to fix it.
_PPF_GOOGLETRANS_MISSING_MSG = (
    "googletrans がインストールされていません。ComfyUI の Python 環境で "
    "`pip install googletrans` を実行して ComfyUI を再起動してください "
    "(requirements.txt 参照) / googletrans is not installed. Run "
    "`pip install googletrans` in ComfyUI's Python environment and restart."
)


async def _ppf_aclose_translator(translator):
    """Best-effort close of googletrans 4.x's underlying httpx AsyncClient.
    Prevents 'coroutine AsyncClient.get was never awaited' warnings when a
    translate call fails partway through. No-op for sync versions."""
    client = getattr(translator, "client", None)
    aclose = getattr(client, "aclose", None)
    if aclose is None:
        return
    try:
        result = aclose()
        import inspect as _inspect
        if _inspect.isawaitable(result):
            await result
    except Exception:
        pass


async def _ppf_googletrans_translate(text, target):
    """Translate via googletrans. Raises _PPFTranslateError with a clear,
    user-facing message if the library is missing or the call fails."""
    try:
        from googletrans import Translator
    except ImportError:
        raise _PPFTranslateError(_PPF_GOOGLETRANS_MISSING_MSG)
    except Exception as e:
        # A broken install (e.g. incompatible httpx) can fail at import time
        # with something other than ImportError — surface it clearly too.
        raise _PPFTranslateError(
            f"googletrans の読み込みに失敗しました / failed to load googletrans: {e}"
        )

    import inspect as _inspect
    translator = Translator()
    try:
        result = translator.translate(text, dest=target)
        # googletrans 4.x's Translator.translate may be a coroutine (httpx-based)
        # or a plain object depending on the installed version.
        if _inspect.isawaitable(result):
            result = await result
        out = getattr(result, "text", None)
        if not isinstance(out, str):
            raise _PPFTranslateError(
                "googletrans から翻訳結果が得られませんでした "
                "/ googletrans returned no text."
            )
        return out
    except _PPFTranslateError:
        raise
    except Exception as e:
        raise _PPFTranslateError(
            f"googletrans の実行に失敗しました / googletrans failed "
            f"({type(e).__name__}): {e}"
        )
    finally:
        await _ppf_aclose_translator(translator)


async def _ppf_translate_text(text, target):
    text = text if isinstance(text, str) else ""
    if not text.strip():
        return ""
    target = _PPF_LANG_ALIASES.get(target, target or "en")
    # Translation is handled entirely by googletrans. Failures raise
    # _PPFTranslateError, which the route turns into a JSON error response.
    return await _ppf_googletrans_translate(text, target)


# Register the route once. Guarded so a missing server / double import never
# breaks node loading.
try:
    from server import PromptServer
    from aiohttp import web as _ppf_web

    _ppf_server = PromptServer.instance
    if _ppf_server is not None and not getattr(_ppf_server, "_ppf_translate_registered", False):
        @_ppf_server.routes.post("/promptpalette_f/translate")
        async def _ppf_translate_route(request):
            try:
                data = await request.json()
            except Exception:
                data = {}
            text = data.get("text", "") if isinstance(data, dict) else ""
            target = data.get("target", "en") if isinstance(data, dict) else "en"
            try:
                translated = await _ppf_translate_text(text, target or "en")
                return _ppf_web.json_response({"translated": translated})
            except Exception as e:
                return _ppf_web.json_response({"error": str(e)}, status=500)

        _ppf_server._ppf_translate_registered = True

    if _ppf_server is not None and not getattr(_ppf_server, "_ppf_plamo_live_registered", False):
        @_ppf_server.routes.post("/promptpalette_f/plamo_translate")
        async def _ppf_plamo_translate_route(request):
            try:
                data = await request.json()
            except Exception:
                data = {}
            result = await _plamo_live_translate(data)
            return _ppf_web.json_response(result, status=500 if "error" in result else 200)

        @_ppf_server.routes.post("/promptpalette_f/plamo_unload")
        async def _ppf_plamo_unload_route(request):
            result = await _plamo_live_unload()
            return _ppf_web.json_response(result, status=500 if "error" in result else 200)

        _ppf_server._ppf_plamo_live_registered = True
except Exception:
    # No server context (e.g. unit import) — the node still loads; translation
    # just won't be available until ComfyUI's server is running.
    pass


class MetadataViewer_F(BaseNodeClass):
    """Show the metadata embedded in an image / video.

    Mainly a viewer that needs no graph run: the file is dropped on the node (or picked with its Load
    button) and parsed entirely in the browser by ``web/metadata_reader.js`` /
    ``web/metadata_viewer.js`` — PNG text chunks, EXIF / XMP, MP4 and Matroska
    tags, and a readable summary (prompts, sampler settings, models, LoRAs)
    built from them. Nothing is uploaded and nothing is stored in the workflow.

    Do NOT move the parsing here — it would need an upload and a queue run,
    which is exactly what the drop path avoids.

    Optional ``image`` input (graph execution): an IMAGE tensor carries no
    metadata, so when the slot is wired the node writes the first image of the
    batch to ComfyUI's temp directory with the SAME text chunks core SaveImage
    embeds (``prompt`` + every ``extra_pnginfo`` key such as ``workflow``) and
    hands the file's location to the frontend through the ``ui`` payload. The
    frontend fetches that file and shows it through the same reader as a
    dropped file. With the slot unwired the node still executes (it is an
    output node) but does nothing.
    """

    _TEMP_PREFIX = "MetadataViewerF_temp"
    _UI_KEY = "mdv_result"

    if V3_AVAILABLE:
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id="MetadataViewer_F",
                display_name="Metadata Viewer-F",
                category="Prompt Palette-F",
                inputs=[io.Image.Input(
                    "image", optional=True,
                    tooltip=(
                        "Optional. When wired, running the graph shows the "
                        "metadata ComfyUI's Save Image would embed for this "
                        "run (prompt, workflow)."
                    ),
                )],
                outputs=[],
                hidden=[io.Hidden.prompt, io.Hidden.extra_pnginfo],
                is_output_node=True,
            )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "image": ("IMAGE", {
                    "tooltip": (
                        "Optional. When wired, running the graph shows the "
                        "metadata ComfyUI's Save Image would embed for this "
                        "run (prompt, workflow)."
                    ),
                }),
            },
            "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"},
        }

    RETURN_TYPES = ()
    RETURN_NAMES = ()
    FUNCTION = "execute"
    OUTPUT_NODE = True
    CATEGORY = "Prompt Palette-F"
    DESCRIPTION = (
        "Drop an image or video on the node to read its embedded metadata "
        "(prompt, workflow, EXIF, video tags) on the spot, without running "
        "the graph. Or wire an image: after a run it shows the metadata "
        "Save Image would embed for that result."
    )

    @staticmethod
    def _metadata_texts(prompt, extra_pnginfo):
        """The PNG text chunks core SaveImage writes, as {key: json string}."""
        texts = {}
        if prompt is not None:
            texts["prompt"] = json.dumps(prompt)
        if isinstance(extra_pnginfo, dict):
            for key, value in extra_pnginfo.items():
                texts[str(key)] = json.dumps(value)
        return texts

    @staticmethod
    def _metadata_disabled():
        """True when ComfyUI runs with --disable-metadata (Save Image then
        embeds nothing, so neither do we)."""
        try:
            from comfy.cli_args import args
            return bool(getattr(args, "disable_metadata", False))
        except Exception:
            return False

    @staticmethod
    def _write_png(path, frame, texts):
        """Write one [H,W,C] float 0..1 frame as a PNG with the given text
        chunks. Returns (width, height)."""
        import numpy as np
        from PIL import Image
        from PIL.PngImagePlugin import PngInfo

        if hasattr(frame, "cpu"):
            frame = frame.cpu().numpy()
        arr = np.clip(255.0 * np.asarray(frame, dtype=np.float32), 0, 255).astype(np.uint8)
        if arr.ndim == 3 and arr.shape[2] == 1:
            arr = arr[:, :, 0]
        img = Image.fromarray(arr)
        info = PngInfo()
        for key, value in texts.items():
            info.add_text(key, value)
        # compress_level 1: same trade-off as core PreviewImage (fast, temp file).
        img.save(path, pnginfo=info, compress_level=1)
        return img.size

    @classmethod
    def execute(cls, image=None, prompt=None, extra_pnginfo=None):
        results = []
        count = 0
        if image is not None:
            try:
                count = len(image)
            except TypeError:
                count = 0
        if count > 0:
            # V3 execution hands hidden inputs over on the class, V1 as kwargs.
            hidden = getattr(cls, "hidden", None)
            if hidden is not None:
                if prompt is None:
                    prompt = getattr(hidden, "prompt", None)
                if extra_pnginfo is None:
                    extra_pnginfo = getattr(hidden, "extra_pnginfo", None)

            disabled = cls._metadata_disabled()
            texts = {} if disabled else cls._metadata_texts(prompt, extra_pnginfo)

            import folder_paths
            frame = image[0]
            height, width = int(frame.shape[0]), int(frame.shape[1])
            folder, name, counter, subfolder, _ = folder_paths.get_save_image_path(
                cls._TEMP_PREFIX, folder_paths.get_temp_directory(), width, height
            )
            filename = f"{name}_{counter:05}_.png"
            cls._write_png(os.path.join(folder, filename), frame, texts)
            results.append({
                "filename": filename,
                "subfolder": subfolder,
                "type": "temp",
                "batch": count,
                "metadata_disabled": disabled,
            })

        # A custom key, NOT "images": that one makes the frontend add its own
        # image preview to the node.
        ui = {cls._UI_KEY: results}
        if V3_AVAILABLE:
            return io.NodeOutput(ui=ui)
        else:
            return {"ui": ui, "result": ()}


# V3 Extension entrypoint (only if V3 is available)
if V3_AVAILABLE:
    class PromptPaletteExtension(ComfyExtension):
        @property
        def web_directory(self):
            return os.path.join(os.path.dirname(os.path.realpath(__file__)), "web")

        async def get_node_list(self):
            return [PromptPalette_F, SimpleMultiConcatText, SimpleKeyValueJson, SimpleCastNumbersToString, GetFirstWord, GetFirstWordList, PromptTabs, PromptTabsTranslate, NodeValueTemplate, GemmaTranslate, GemmaImagePrompt, PlamoTranslate_F, MetadataViewer_F]

    async def comfy_entrypoint():
        return PromptPaletteExtension()


# Legacy V1 exports for backward compatibility
NODE_CLASS_MAPPINGS = {
    "PromptPalette_F": PromptPalette_F,
    "SimpleMultiConcatText": SimpleMultiConcatText,
    "SimpleKeyValueJson": SimpleKeyValueJson,
    "SimpleCastNumbersToString": SimpleCastNumbersToString,
    "GetFirstWord": GetFirstWord,
    "GetFirstWordList": GetFirstWordList,
    "PromptTabs": PromptTabs,
    "PromptTabsTranslate": PromptTabsTranslate,
    "NodeValueTemplate": NodeValueTemplate,
    "GemmaTranslate": GemmaTranslate,
    "GemmaImagePrompt": GemmaImagePrompt,
    "PlamoTranslate_F": PlamoTranslate_F,
    "MetadataViewer_F": MetadataViewer_F,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "PromptPalette_F": "PromptPalette-F",
    "SimpleMultiConcatText": "Simple Multi Concat Text",
    "SimpleKeyValueJson": "Simple Key Value JSON",
    "SimpleCastNumbersToString": "Simple Cast Numbers to String",
    "GetFirstWord": "Get First Word",
    "GetFirstWordList": "Get First Word (List)",
    "PromptTabs": "Prompt Tabs",
    "PromptTabsTranslate": "Prompt Tabs + Translate",
    "NodeValueTemplate": "Node Value Template",
    "GemmaTranslate": "Gemma Translate",
    "GemmaImagePrompt": "Gemma Image Prompt",
    "PlamoTranslate_F": "PlamoTranslate-F",
    "MetadataViewer_F": "Metadata Viewer-F",
}
WEB_DIRECTORY = os.path.join(os.path.dirname(os.path.realpath(__file__)), "web")
