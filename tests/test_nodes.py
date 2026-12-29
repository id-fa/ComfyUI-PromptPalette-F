"""Backend unit tests for ComfyUI-PromptPalette-F.

These run WITHOUT a ComfyUI server. nodes.py imports cleanly standalone:
`comfy_api.latest` is optional (V3_AVAILABLE becomes False), and the
translate route registration is guarded by try/except. In this mode every
node's execute() returns a plain tuple (the V1 format), which is what we
assert against here.

Run from the repo root:

    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest
from fractions import Fraction

# Make the repo root importable so `import nodes` works from anywhere.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nodes  # noqa: E402
from nodes import (  # noqa: E402
    PromptPalette_F,
    SimpleMultiConcatText,
    SimpleKeyValueJson,
    SimpleCastNumbersToString,
    GetFirstWord,
    GetFirstWordList,
    PromptTabs,
    PromptTabsTranslate,
    NodeValueTemplate,
    GemmaTranslate,
    GemmaImagePrompt,
    PlamoTranslate_F,
)


class TestStaticInitMappings(unittest.TestCase):
    """__init__.py must spell both mappings out as dict literals.

    ComfyUI Manager's crawler reads __init__.py as text instead of importing
    it, so the mappings are duplicated there on purpose. These tests parse the
    file (no import — it uses a relative import) and make sure the copy has
    not drifted from nodes.py.
    """

    @staticmethod
    def _literal_dicts():
        import ast

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "__init__.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        found = {}
        for stmt in tree.body:
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                target = stmt.targets[0]
                if isinstance(target, ast.Name) and isinstance(stmt.value, ast.Dict):
                    found[target.id] = stmt.value
        return found

    def test_class_mappings_are_a_literal_matching_nodes(self):
        import ast

        node = self._literal_dicts().get("NODE_CLASS_MAPPINGS")
        self.assertIsNotNone(node, "NODE_CLASS_MAPPINGS must be a dict literal")
        static = {}
        for key, value in zip(node.keys, node.values):
            self.assertIsInstance(key, ast.Constant)
            self.assertIsInstance(value, ast.Name)
            static[key.value] = value.id
        self.assertEqual(
            static,
            {k: cls.__name__ for k, cls in nodes.NODE_CLASS_MAPPINGS.items()},
        )

    def test_display_names_are_a_literal_matching_nodes(self):
        import ast

        node = self._literal_dicts().get("NODE_DISPLAY_NAME_MAPPINGS")
        self.assertIsNotNone(node, "NODE_DISPLAY_NAME_MAPPINGS must be a dict literal")
        self.assertEqual(ast.literal_eval(node), nodes.NODE_DISPLAY_NAME_MAPPINGS)


class TestMetadataViewerF(unittest.TestCase):
    def test_image_slot_is_optional_and_there_are_no_outputs(self):
        cls = nodes.MetadataViewer_F
        types = cls.INPUT_TYPES()
        self.assertEqual(types["required"], {})
        self.assertEqual(types["optional"]["image"][0], "IMAGE")
        # The same hidden inputs core SaveImage asks for.
        self.assertEqual(types["hidden"], {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"})
        self.assertEqual(cls.RETURN_TYPES, ())
        # Must be an output node, or ComfyUI never runs it (it has no outputs).
        self.assertTrue(cls.OUTPUT_NODE)

    def test_unwired_run_does_nothing(self):
        # Dropping a file needs no graph run; an unwired node that is executed
        # anyway must not touch the disk or replace what the viewer shows.
        out = nodes.MetadataViewer_F.execute()
        self.assertEqual(out, {"ui": {"mdv_result": []}, "result": ()})

    def test_metadata_texts_match_save_image(self):
        import json
        prompt = {"3": {"class_type": "KSampler", "inputs": {"seed": 7}}}
        extra = {"workflow": {"nodes": [1, 2]}, "note": "日本語"}
        texts = nodes.MetadataViewer_F._metadata_texts(prompt, extra)
        self.assertEqual(list(texts), ["prompt", "workflow", "note"])
        self.assertEqual(json.loads(texts["prompt"]), prompt)
        self.assertEqual(json.loads(texts["workflow"]), extra["workflow"])
        self.assertEqual(json.loads(texts["note"]), "日本語")
        # API runs carry no extra_pnginfo; a missing prompt adds no key.
        self.assertEqual(nodes.MetadataViewer_F._metadata_texts(None, None), {})

    def test_written_png_carries_the_text_chunks(self):
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest("numpy / Pillow not installed")
        import tempfile
        frame = np.zeros((4, 6, 3), dtype=np.float32)
        frame[..., 0] = 1.0
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.png")
            size = nodes.MetadataViewer_F._write_png(path, frame, {"prompt": '{"a": 1}'})
            self.assertEqual(size, (6, 4))
            with Image.open(path) as img:
                self.assertEqual(img.text, {"prompt": '{"a": 1}'})
                self.assertEqual(img.getpixel((0, 0)), (255, 0, 0))


class TestStandaloneImport(unittest.TestCase):
    def test_runs_in_v1_mode(self):
        # The whole point: these tests exercise the V1 (tuple) return path.
        self.assertFalse(nodes.V3_AVAILABLE)

    def test_all_nodes_registered(self):
        self.assertEqual(
            set(nodes.NODE_CLASS_MAPPINGS),
            {
                "PromptPalette_F", "SimpleMultiConcatText", "SimpleKeyValueJson", "GetFirstWord",
                "SimpleCastNumbersToString",
                "GetFirstWordList", "PromptTabs", "PromptTabsTranslate",
                "NodeValueTemplate", "GemmaTranslate", "GemmaImagePrompt",
                "PlamoTranslate_F", "MetadataViewer_F",
            },
        )

    def test_display_names_cover_all_classes(self):
        self.assertEqual(
            set(nodes.NODE_CLASS_MAPPINGS),
            set(nodes.NODE_DISPLAY_NAME_MAPPINGS),
        )

    def test_all_input_io_types_are_hashable_strings(self):
        # Every node here subclasses io.ComfyNode, so ComfyUI treats them as V3
        # and runs INPUT_TYPES through parse_class_inputs, which does
        # `value[0] in DYNAMIC_INPUT_LOOKUP` (a dict). If an input's io_type
        # (value[0]) is a bare list — e.g. a combo declared as
        # (["English", ...], {...}) — that hashes a list and ComfyUI raises
        # "unhashable type: 'list'" at prompt validation. Combos must instead be
        # ("COMBO", {"options": [...]}). This guards every node's INPUT_TYPES.
        for name, cls in nodes.NODE_CLASS_MAPPINGS.items():
            spec = cls.INPUT_TYPES()
            for category in ("required", "optional"):
                for input_name, value in spec.get(category, {}).items():
                    io_type = value[0]
                    self.assertIsInstance(
                        io_type, str,
                        f"{name}.{input_name} io_type must be a string "
                        f"(got {type(io_type).__name__}); use "
                        f'("COMBO", {{"options": [...]}}) for dropdowns',
                    )
                    # Must be hashable (this is exactly what ComfyUI does).
                    hash(io_type)


class _FakeClip:
    """Minimal stand-in for a Gemma4 CLIP. Records the instruction prompt and
    returns a canned, deliberately-messy generation so the cleanup logic is
    exercised."""

    def __init__(self, raw="```\nTranslation: \"Hello world\"\n```"):
        self.raw = raw
        self.last_prompt = None

    def tokenize(self, prompt, **kwargs):
        self.last_prompt = prompt
        return {"prompt": prompt}

    def generate(self, tokens, **kwargs):
        return [1, 2, 3]

    def decode(self, ids):
        return self.raw


class TestGemmaTranslate(unittest.TestCase):
    def test_empty_source_returns_empty(self):
        clip = _FakeClip()
        out = GemmaTranslate.execute(clip, text="   ", target_language="English")
        self.assertEqual(out["result"], ("   ", ""))
        # No generation should have been attempted for blank input.
        self.assertIsNone(clip.last_prompt)

    def test_translation_cleaned(self):
        clip = _FakeClip()
        out = GemmaTranslate.execute(clip, text="こんにちは", target_language="English")
        source, translated = out["result"]
        self.assertEqual(source, "こんにちは")
        # Code fence, "Translation:" label and surrounding quotes all stripped.
        self.assertEqual(translated, "Hello world")
        # ui payload mirrors the translated output for the frontend.
        self.assertEqual(out["ui"], {"translated": ["Hello world"]})

    def test_target_language_in_prompt(self):
        clip = _FakeClip(raw="你好")
        GemmaTranslate.execute(clip, text="hello", target_language="Chinese")
        self.assertIn("Chinese (Simplified)", clip.last_prompt)
        self.assertIn("hello", clip.last_prompt)

    def test_generation_error_is_caught(self):
        class _BoomClip(_FakeClip):
            def generate(self, tokens, **kwargs):
                raise RuntimeError("model exploded")

        out = GemmaTranslate.execute(_BoomClip(), text="x", target_language="English")
        source, translated = out["result"]
        self.assertEqual(source, "x")
        self.assertIn("Gemma Translate error", translated)
        self.assertIn("model exploded", translated)

    def test_reasoning_block_is_stripped(self):
        # Qwen tokenizers decode <think> as plain text; it must not reach the
        # translated output.
        clip = _FakeClip(raw="<think>\nthe user wants English\n</think>\n\nHello world")
        _, translated = GemmaTranslate.execute(clip, text="こんにちは")["result"]
        self.assertEqual(translated, "Hello world")

    def test_think_tag_inside_the_answer_is_kept(self):
        # Only a block that OPENS the text is reasoning.
        clip = _FakeClip(raw="The tag </think> closes a block")
        _, translated = GemmaTranslate.execute(clip, text="x")["result"]
        self.assertEqual(translated, "The tag </think> closes a block")

    def test_unclosed_reasoning_is_reported(self):
        clip = _FakeClip(raw="<think>\nstill thinking when max_length ran out")
        _, translated = GemmaTranslate.execute(clip, text="x")["result"]
        self.assertIn("Gemma Translate error", translated)
        self.assertIn("max_length", translated)

    def test_generation_disables_mtp(self):
        # Qwen3.5/3.6/3.8 MTP speculative decoding garbles text-only prompts.
        seen = {}

        class _Clip(_FakeClip):
            def generate(self, tokens, **kwargs):
                seen.update(kwargs)
                return [1]

        GemmaTranslate.execute(_Clip(raw="ok"), text="x")
        self.assertIs(seen.get("mtp"), False)
        self.assertIs(seen.get("do_sample"), False)

    def test_generation_without_mtp_argument_still_works(self):
        # A ComfyUI build whose clip.generate has no mtp= parameter.
        seen = {}

        class _Clip(_FakeClip):
            def generate(self, tokens, do_sample=True, max_length=256,
                         temperature=1.0, top_k=50, top_p=0.95, min_p=0.0,
                         repetition_penalty=1.0, seed=None, presence_penalty=0.0):
                seen["do_sample"] = do_sample
                return [1]

        _, translated = GemmaTranslate.execute(_Clip(raw="ok"), text="x")["result"]
        self.assertEqual(translated, "ok")
        self.assertIs(seen["do_sample"], False)

    def test_clean_translation_helper(self):
        self.assertEqual(GemmaTranslate._clean_translation("  hi  "), "hi")
        self.assertEqual(GemmaTranslate._clean_translation('"quoted"'), "quoted")
        self.assertEqual(GemmaTranslate._clean_translation("「日本語」"), "日本語")
        self.assertEqual(
            GemmaTranslate._clean_translation("```json\nfoo\n```"), "foo"
        )


class _FakeVisionClip:
    """Stand-in for a Gemma4 vision CLIP. Records the prompt and whether an image
    or a video was passed, and returns a canned POSITIVE/NEGATIVE generation.

    Exposes a `tokenizer.tokenize_with_weights` whose signature declares an
    explicit `video` parameter so GemmaImagePrompt._tokenizer_accepts routes the
    video batch through the native video= path (as it would for Gemma4)."""

    def __init__(self, raw="POSITIVE: a cat sitting on a sofa\nNEGATIVE: blurry, lowres"):
        self.raw = raw
        self.last_prompt = None
        self.got_image = False
        self.got_video = False
        self.tokenizer = self  # so _tokenizer_accepts can introspect the signature

    def tokenize(self, prompt, image=None, video=None, **kwargs):
        self.last_prompt = prompt
        self.got_image = image is not None
        self.got_video = video is not None
        return {"prompt": prompt}

    def tokenize_with_weights(self, text, image=None, video=None, **kwargs):
        # Only the SIGNATURE is read (by _tokenizer_accepts); never called.
        raise NotImplementedError

    def generate(self, tokens, **kwargs):
        return [1, 2, 3]

    def decode(self, ids):
        return self.raw


class _FrameBatch:
    """Tiny stand-in for an IMAGE batch tensor: has a `.shape` (frames, H, W, C)
    and supports list-index selection like video[[0, 2, 4]]."""

    def __init__(self, frames):
        self.frames = list(frames)

    @property
    def shape(self):
        return (len(self.frames), 2, 2, 3)

    def __getitem__(self, idx):
        return _FrameBatch([self.frames[i] for i in idx])


class _PixelBatch:
    """Frame batch double where each frame is ONE scalar brightness value.

    Supports the tensor operations _change_scores performs (list/slice/tuple
    indexing, .float(), .abs(), .mean(dim=...)), so the change-based frame
    selection can be exercised without torch."""

    def __init__(self, values):
        self.values = list(values)

    @property
    def shape(self):
        return (len(self.values), 8, 8, 3)

    def __len__(self):
        return len(self.values)

    def __getitem__(self, idx):
        if isinstance(idx, list):
            return _PixelBatch([self.values[i] for i in idx])
        if isinstance(idx, slice):
            return _PixelBatch(self.values[idx])
        if isinstance(idx, tuple):
            # A strided view like [:, ::h, ::w, :3] — the scalar per frame is
            # unchanged, only the frame axis selection matters here.
            return _PixelBatch(self.values[idx[0]])
        return self.values[idx]

    def float(self):
        return self

    def abs(self):
        return _PixelBatch([abs(v) for v in self.values])

    def __sub__(self, other):
        return _PixelBatch([a - b for a, b in zip(self.values, other.values)])

    def mean(self, dim=None):
        return list(self.values)


class _Components:
    def __init__(self, images, frame_rate=None):
        self.images = images
        self.frame_rate = frame_rate


class _FakeVideoObject:
    """Stand-in for a ComfyUI VIDEO (comfy_api VideoInput)."""

    def __init__(self, images, frame_rate=None):
        self._images = images
        self._rate = frame_rate

    def get_components(self):
        return _Components(self._images, self._rate)


class TestGemmaImagePrompt(unittest.TestCase):
    def test_no_image_no_instruction_returns_empty(self):
        clip = _FakeVisionClip()
        out = GemmaImagePrompt.execute(clip, image=None, instruction="   ")
        self.assertEqual(out["result"], ("", ""))
        self.assertIsNone(clip.last_prompt)  # no generation attempted

    def test_parses_positive_and_negative(self):
        clip = _FakeVisionClip()
        out = GemmaImagePrompt.execute(
            clip, image=object(), target_model="SDXL")
        positive, negative = out["result"]
        self.assertEqual(positive, "a cat sitting on a sofa")
        self.assertEqual(negative, "blurry, lowres")
        self.assertEqual(out["ui"], {
            "positive": ["a cat sitting on a sofa"],
            "negative": ["blurry, lowres"],
        })
        self.assertTrue(clip.got_image)  # image forwarded to the tokenizer

    def test_no_image_uses_instruction_only(self):
        clip = _FakeVisionClip(raw="POSITIVE: a red sports car\nNEGATIVE:")
        out = GemmaImagePrompt.execute(
            clip, image=None, instruction="a red sports car")
        positive, negative = out["result"]
        self.assertEqual(positive, "a red sports car")
        self.assertEqual(negative, "")
        self.assertFalse(clip.got_image)
        self.assertIn("a red sports car", clip.last_prompt)

    def test_settings_shape_the_request(self):
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, image=object(), output_format="Danbooru tags",
            target_model="SDXL", detail_mode="Expand detail")
        p = clip.last_prompt
        self.assertIn("Danbooru", p)
        self.assertIn("SDXL", p)
        self.assertIn("negative prompt", p.lower())
        self.assertIn("enrich", p.lower())

    def test_flux_does_not_request_negative_prompt(self):
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(clip, image=object(), target_model="FLUX")
        p = clip.last_prompt
        self.assertIn("FLUX", p)
        # FLUX branch tells the model to leave the negative prompt empty and
        # must NOT ask it to "Also provide a concise negative prompt" (SDXL only).
        self.assertNotIn("Also provide a concise negative prompt", p)
        self.assertIn("leave the negative", p.lower())

    def test_empty_negative_placeholder_normalized(self):
        clip = _FakeVisionClip(raw="POSITIVE: a tree\nNEGATIVE: (empty)")
        _, negative = GemmaImagePrompt.execute(clip, image=object())["result"]
        self.assertEqual(negative, "")

    def test_missing_labels_fall_back_to_positive(self):
        clip = _FakeVisionClip(raw="just a plain prompt with no labels")
        positive, negative = GemmaImagePrompt.execute(clip, image=object())["result"]
        self.assertEqual(positive, "just a plain prompt with no labels")
        self.assertEqual(negative, "")

    def test_reasoning_block_is_stripped(self):
        clip = _FakeVisionClip(
            raw="<think>\nPOSITIVE: a draft idea\n</think>\n\n"
                "POSITIVE: a cat sitting on a sofa\nNEGATIVE:")
        positive, negative = GemmaImagePrompt.execute(clip, image=object())["result"]
        self.assertEqual(positive, "a cat sitting on a sofa")
        self.assertEqual(negative, "")

    def test_unclosed_reasoning_stops_the_job(self):
        clip = _FakeVisionClip(raw="<think>\nstill thinking when max_length ran out")
        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(clip, image=object())
        self.assertIn("max_length", str(ctx.exception))

    def test_generation_error_propagates(self):
        # Errors must stop the job instead of being written into the output.
        class _BoomClip(_FakeVisionClip):
            def generate(self, tokens, **kwargs):
                raise RuntimeError("vision exploded")

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_BoomClip(), image=object())
        self.assertIn("vision exploded", str(ctx.exception))

    def test_error_names_the_stage_and_a_likely_cause(self):
        # A raw traceback says nothing about WHY, so the message must carry a
        # stage and a best-guess cause alongside the original error.
        class _BoomClip(_FakeVisionClip):
            def generate(self, tokens, **kwargs):
                raise ValueError("something nobody predicted")

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_BoomClip(), image=object())
        msg = str(ctx.exception)
        self.assertIn("generation", msg)          # stage
        self.assertIn("likely cause", msg)        # hint section
        self.assertIn("gemma4", msg)              # generic checklist
        self.assertIn("ValueError", msg)          # original error kept

    def test_clip_without_generate_is_rejected_with_a_reason(self):
        # The most common setup mistake: a plain SD/SDXL CLIP wired into `clip`.
        class _PlainClip:
            def tokenize(self, prompt, **kwargs):
                return {}

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_PlainClip(), instruction="a cat")
        msg = str(ctx.exception)
        self.assertIn("generate", msg)   # names what is missing
        self.assertIn("CLIPLoader", msg)
        self.assertIn("gemma4", msg)

    def test_text_only_model_with_an_image_says_it_is_not_vision(self):
        class _TextOnlyClip(_FakeVisionClip):
            def tokenize_with_weights(self, text, return_word_ids=False):
                raise NotImplementedError

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_TextOnlyClip(), image=object())
        self.assertIn("vision", str(ctx.exception))

    def test_out_of_memory_hint(self):
        class _OomClip(_FakeVisionClip):
            def generate(self, tokens, **kwargs):
                raise RuntimeError("CUDA out of memory. Tried to allocate 2 GiB")

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_OomClip(), image=object())
        self.assertIn("VRAM", str(ctx.exception))

    def test_video_decode_failure_hint(self):
        class _BadVideo:
            def get_components(self):
                raise RuntimeError("could not demux stream")

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_FakeVisionClip(), video=_BadVideo())
        msg = str(ctx.exception)
        self.assertIn("video frame extraction", msg)   # stage
        self.assertIn("Load Video", msg)

    def test_unexpected_image_kwarg_hint(self):
        # A tokenizer that takes **kwargs passes _check_clip, then blows up at
        # generation time - the hint has to be recovered from the message.
        class _SwallowingClip(_FakeVisionClip):
            def tokenize(self, prompt, **kwargs):
                raise TypeError(
                    "tokenize_with_weights() got an unexpected keyword "
                    "argument 'image'")

            def tokenize_with_weights(self, text, **kwargs):
                raise NotImplementedError

        with self.assertRaises(RuntimeError) as ctx:
            GemmaImagePrompt.execute(_SwallowingClip(), image=object())
        self.assertIn("vision", str(ctx.exception))

    def test_default_mode_is_generation(self):
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(clip, image=object())
        # Generation mode asks to recreate a similar NEW image, not to edit.
        self.assertIn("visually similar", clip.last_prompt)
        self.assertNotIn("EDITING INSTRUCTION", clip.last_prompt)

    def test_edit_instruction_mode_request(self):
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, image=object(),
            instruction="make the car blue",
            prompt_mode="Edit instruction (change description)")
        p = clip.last_prompt
        # Edit mode must ask for a change description (before -> after), not a
        # plain recreation prompt.
        self.assertIn("EDITING INSTRUCTION", p)
        self.assertIn("original element", p)
        self.assertIn("what it should become", p)
        self.assertNotIn("visually similar", p)
        self.assertIn("User's requested edit: make the car blue", p)

    def test_edit_mode_leaves_negative_empty_instruction(self):
        # Even with SDXL selected, edit mode tells the model not to use a
        # negative prompt (image-editing models are instruction-based).
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, image=object(), target_model="SDXL",
            prompt_mode="Edit instruction (change description)")
        p = clip.last_prompt
        self.assertIn("do not use a negative prompt", p)
        self.assertNotIn("Also provide a concise negative prompt", p)

    def test_video_ltxv_mode_request(self):
        clip = _FakeVisionClip(
            raw="POSITIVE: a woman turns toward the camera as it pushes in\nNEGATIVE:")
        out = GemmaImagePrompt.execute(
            clip, video=object(),
            prompt_mode="Video description (LTXV)")
        p = clip.last_prompt
        # LTXV mode targets a text-to-video model with an LTX-2-style request.
        self.assertIn("text-to-video", p.lower())
        self.assertIn("LTXV", p)
        self.assertIn("present tense", p.lower())
        self.assertIn("camera", p.lower())
        self.assertIn("chronological", p.lower())
        # Video models get a positive-only prompt.
        self.assertIn("leave the negative prompt empty", p.lower())
        self.assertNotIn("visually similar", p)
        self.assertNotIn("EDITING INSTRUCTION", p)
        positive, negative = out["result"]
        self.assertEqual(negative, "")

    def test_video_routed_through_video_kwarg(self):
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, video=object(),
            prompt_mode="Video description (LTXV)")
        # A tokenizer with a native video= param (Gemma4-like) receives the
        # frames as video=, not image=.
        self.assertTrue(clip.got_video)
        self.assertFalse(clip.got_image)

    def test_video_falls_back_to_image_kwarg(self):
        # A tokenizer WITHOUT a native video= param (Qwen3-VL-like: only image=)
        # receives the frame batch as image=.
        class _NoVideoClip(_FakeVisionClip):
            def tokenize_with_weights(self, text, image=None, **kwargs):
                raise NotImplementedError

        clip = _NoVideoClip()
        GemmaImagePrompt.execute(
            clip, video=object(),
            prompt_mode="Video description (LTXV)")
        self.assertTrue(clip.got_image)
        self.assertFalse(clip.got_video)

    def test_ltxv_without_video_uses_instruction(self):
        clip = _FakeVisionClip(raw="POSITIVE: a car drives down a rainy street\nNEGATIVE:")
        GemmaImagePrompt.execute(
            clip, image=None, video=None,
            instruction="a car driving in the rain",
            prompt_mode="Video description (LTXV)")
        p = clip.last_prompt
        self.assertIn("text-to-video", p.lower())
        self.assertIn("User's requested motion/scene: a car driving in the rain", p)

    def test_video_takes_precedence_over_image(self):
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, image=object(), video=object(),
            prompt_mode="Video description (LTXV)")
        # When both are wired, the video path wins.
        self.assertTrue(clip.got_video)
        self.assertFalse(clip.got_image)

    def test_video_object_frames_are_extracted(self):
        # ComfyUI core's "Load Video" outputs a VIDEO object (VideoInput), not an
        # IMAGE batch. Its frames are pulled out via get_components().images.
        batch = _FrameBatch(range(30))
        frames = GemmaImagePrompt._extract_video_frames(_FakeVideoObject(batch))
        self.assertIs(frames, batch)

        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, video=_FakeVideoObject(batch), max_frames=4,
            prompt_mode="Video description (LTXV)")
        self.assertTrue(clip.got_video)
        self.assertFalse(clip.got_image)

    def test_video_input_accepts_image_and_video_types(self):
        # The slot must accept BOTH a VIDEO output (core Load Video) and an
        # IMAGE frame batch (VHS-style loaders).
        video_type = GemmaImagePrompt.INPUT_TYPES()["optional"]["video"][0]
        self.assertEqual(set(video_type.split(",")), {"IMAGE", "VIDEO"})

    def test_extract_video_frames_passthrough(self):
        # A plain IMAGE batch (no get_components) is used as-is; None stays None.
        batch = _FrameBatch(range(3))
        self.assertIs(GemmaImagePrompt._extract_video_frames(batch), batch)
        self.assertIsNone(GemmaImagePrompt._extract_video_frames(None))

    def test_select_frames_favours_the_biggest_change(self):
        # A clip that holds still and then cuts: the cut is at frame 37, which
        # an evenly spaced sample (0/15/30/45) walks straight past.
        batch = _PixelBatch([0.0] * 37 + [100.0] * 23)
        idx = GemmaImagePrompt._select_frame_indices(batch, 4, fps=1.0)
        self.assertEqual(len(idx), 4)
        self.assertIn(37, idx)          # the cut itself
        self.assertIn(0, idx)           # first frame never given up
        self.assertIn(59, idx)          # last frame never given up

    def test_select_frames_on_a_static_clip(self):
        # Nothing moves: the budget still returns exactly max_frames frames,
        # with both ends kept.
        batch = _PixelBatch([5.0] * 40)
        idx = GemmaImagePrompt._select_frame_indices(batch, 5, fps=1.0)
        self.assertEqual(len(idx), 5)
        self.assertEqual(idx[0], 0)
        self.assertEqual(idx[-1], 39)
        self.assertEqual(idx, sorted(set(idx)))

    def test_select_by_change_keeps_both_ends(self):
        # Pure selection logic: scores 0..n, both ends forced in first.
        scores = [0.0, 1.0, 9.0, 2.0, 8.0, 0.0]
        self.assertEqual(
            GemmaImagePrompt._select_by_change(scores, 4), [0, 2, 4, 5])
        # Budget at or above the candidate count → everything is kept.
        self.assertEqual(
            GemmaImagePrompt._select_by_change([0.0, 1.0], 5), [0, 1])

    def test_candidate_indices_cover_the_whole_clip(self):
        # ~1 candidate per second, last frame always included.
        idx = GemmaImagePrompt._candidate_indices(120, 24.0, 4)
        self.assertEqual(idx[0], 0)
        self.assertEqual(idx[-1], 119)
        # A short clip is sampled faster so the frame budget can still be met.
        short = GemmaImagePrompt._candidate_indices(20, 24.0, 8)
        self.assertGreaterEqual(len(short), 8)

    def test_extract_video_reads_the_frame_rate(self):
        batch = _PixelBatch([0.0] * 4)
        frames, fps = GemmaImagePrompt._extract_video(
            _FakeVideoObject(batch, frame_rate=Fraction(30, 1)))
        self.assertIs(frames, batch)
        self.assertEqual(fps, 30.0)
        # A bare IMAGE batch carries no timeline.
        self.assertEqual(GemmaImagePrompt._extract_video(batch), (batch, None))
        self.assertEqual(GemmaImagePrompt._extract_video(None), (None, None))

    def test_frame_times_need_a_frame_rate(self):
        self.assertEqual(
            GemmaImagePrompt._frame_times([0, 12, 24], 24.0), [0.0, 0.5, 1.0])
        self.assertEqual(GemmaImagePrompt._frame_times([0, 5], None), [])
        self.assertEqual(GemmaImagePrompt._frame_times([0, 5], 0), [])

    def test_request_states_the_frame_timestamps(self):
        # The selection is uneven, so the request has to say so — otherwise a
        # held shot followed by a cut reads as steady motion.
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip,
            video=_FakeVideoObject(
                _PixelBatch([0.0] * 60), frame_rate=Fraction(24, 1)),
            max_frames=4, prompt_mode="Video description (LTXV)")
        p = clip.last_prompt
        self.assertIn("4 frames sampled from the clip at", p)
        self.assertIn("0.0s", p)
        self.assertIn("spacing is uneven", p)

    def test_request_omits_timestamps_without_a_frame_rate(self):
        # An IMAGE batch (VHS-style loader) has no frame rate to quote.
        clip = _FakeVisionClip()
        GemmaImagePrompt.execute(
            clip, video=_PixelBatch([0.0] * 60), max_frames=4,
            prompt_mode="Video description (LTXV)")
        p = clip.last_prompt
        self.assertIn("4 frames sampled from the clip", p)
        self.assertNotIn("0.0s", p)
        self.assertIn("do not assume a constant interval", p)

    def test_sample_frames_caps_count(self):
        # More frames than max_frames → sampled down to max_frames (this batch
        # supports no tensor ops, so the even-spacing fallback runs).
        sampled = GemmaImagePrompt._sample_frames(_FrameBatch(range(30)), 8)
        self.assertEqual(sampled.shape[0], 8)
        # Fewer frames than max_frames → returned unchanged.
        small = GemmaImagePrompt._sample_frames(_FrameBatch(range(5)), 8)
        self.assertEqual(small.shape[0], 5)
        # Non-tensor sentinel → passthrough (no crash).
        sentinel = object()
        self.assertIs(GemmaImagePrompt._sample_frames(sentinel, 8), sentinel)


class TestPromptPaletteF(unittest.TestCase):
    def test_basic_join(self):
        text, selected_text, selected_list = PromptPalette_F.execute(
            "a\nb\nc", separator=", ")
        self.assertEqual(text, "a, b, c")
        self.assertEqual(selected_text, "a\nb\nc")
        self.assertEqual(selected_list, ["a", "b", "c"])

    def test_toggle_comment_filtered(self):
        text, _, lst = PromptPalette_F.execute("a\n//b\nc", separator=", ")
        self.assertEqual(text, "a, c")
        self.assertEqual(lst, ["a", "c"])

    def test_description_comment_filtered(self):
        text, _, _ = PromptPalette_F.execute("# note\na", separator=", ")
        self.assertEqual(text, "a")

    def test_inline_comment_stripped(self):
        text, _, _ = PromptPalette_F.execute("a // inline\nb", separator=", ")
        self.assertEqual(text, "a, b")

    def test_empty_lines_skipped(self):
        text, _, _ = PromptPalette_F.execute("a\n\n\nb", separator=", ")
        self.assertEqual(text, "a, b")

    def test_empty_separator_no_spacing(self):
        text, _, _ = PromptPalette_F.execute("a\nb", separator="")
        self.assertEqual(text, "ab")

    def test_separator_newline(self):
        text, _, _ = PromptPalette_F.execute(
            "a\nb", separator=",", separator_newline=True)
        self.assertEqual(text, "a,\nb")

    def test_trailing_separator(self):
        text, _, _ = PromptPalette_F.execute(
            "a\nb", separator=", ", trailing_separator=True)
        self.assertEqual(text, "a, b, ")

    def test_add_newline(self):
        text, _, _ = PromptPalette_F.execute("a\nb", separator=", ", add_newline=True)
        self.assertEqual(text, "a, b\n")

    def test_group_tags_removed(self):
        text, _, lst = PromptPalette_F.execute("cat [animals]\ndog [animals]")
        self.assertEqual(text, "cat, dog")
        self.assertEqual(lst, ["cat", "dog"])

    def test_escaped_brackets_preserved(self):
        text, _, _ = PromptPalette_F.execute(r"foo \[literal\] [grp]")
        self.assertEqual(text, "foo [literal]")

    def test_prefix_plain_concat(self):
        text, _, _ = PromptPalette_F.execute("a\nb", prefix="P:", separator=", ")
        self.assertEqual(text, "P:a, b")

    def test_prefix_with_separator(self):
        text, _, _ = PromptPalette_F.execute(
            "a\nb", prefix="P", separator=", ", prefix_separator=True)
        self.assertEqual(text, "P, a, b")

    def test_prefix_non_string_coerced(self):
        # A boolean leaking into prefix must not become "False".
        text, _, _ = PromptPalette_F.execute("a", prefix=False, separator=", ")  # type: ignore[arg-type]
        self.assertEqual(text, "a")

    def test_weight_stripped_in_list_outputs_only(self):
        text, selected_text, lst = PromptPalette_F.execute("(cat:1.5)\ndog")
        # main text keeps the weight notation
        self.assertEqual(text, "(cat:1.5), dog")
        # list outputs are clean
        self.assertEqual(lst, ["cat", "dog"])
        self.assertEqual(selected_text, "cat\ndog")

    def test_preview_override_wins_for_text_only(self):
        text, selected_text, lst = PromptPalette_F.execute(
            "a\nb", preview_override="OVERRIDE")
        self.assertEqual(text, "OVERRIDE")
        # list outputs still reflect the real selection
        self.assertEqual(lst, ["a", "b"])
        self.assertEqual(selected_text, "a\nb")

    def test_empty_when_no_selection_returns_none(self):
        result = PromptPalette_F.execute("//a\n//b", empty_when_no_selection=True)
        self.assertEqual(result, (None, None, None))

    def test_empty_when_no_selection_off_returns_empty_string(self):
        text, selected_text, lst = PromptPalette_F.execute(
            "//a", empty_when_no_selection=False)
        self.assertEqual(text, "")
        self.assertEqual(lst, [])

    def test_preview_override_beats_empty_toggle(self):
        text, _, _ = PromptPalette_F.execute(
            "//a", preview_override="X", empty_when_no_selection=True)
        self.assertEqual(text, "X")


class TestStripWeightNotation(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(PromptPalette_F.strip_weight_notation("(cat:1.5)"), "cat")

    def test_nested(self):
        self.assertEqual(PromptPalette_F.strip_weight_notation("((a:1.2):1.5)"), "a")

    def test_plain_parens_untouched(self):
        self.assertEqual(PromptPalette_F.strip_weight_notation("(cat)"), "(cat)")

    def test_negative_weight(self):
        self.assertEqual(PromptPalette_F.strip_weight_notation("(a:-1.0)"), "a")

    def test_no_weight(self):
        self.assertEqual(PromptPalette_F.strip_weight_notation("plain"), "plain")


class TestSimpleMultiConcatText(unittest.TestCase):
    def test_basic(self):
        (out,) = SimpleMultiConcatText.execute(text1="a", text2="b", separator=", ")
        self.assertEqual(out, "a, b")

    def test_empty_inputs_filtered(self):
        (out,) = SimpleMultiConcatText.execute(
            text1="a", text2="", text3="c", separator=",")
        self.assertEqual(out, "a,c")

    def test_none_inputs_filtered(self):
        (out,) = SimpleMultiConcatText.execute(text1="a", text2=None, separator=",")  # type: ignore[arg-type]
        self.assertEqual(out, "a")

    def test_separator_newline_with_empty_separator(self):
        (out,) = SimpleMultiConcatText.execute(
            text1="a", text2="b", separator="", separator_newline=True)
        self.assertEqual(out, "a\nb")

    def test_separator_escape_sequences_expanded(self):
        (out,) = SimpleMultiConcatText.execute(
            text1="a", text2="b", text3="c", separator="\\n")
        self.assertEqual(out, "a\nb\nc")
        (out,) = SimpleMultiConcatText.execute(
            text1="a", text2="b", separator=",\\t")
        self.assertEqual(out, "a,\tb")
        (out,) = SimpleMultiConcatText.execute(
            text1="a", text2="b", separator="\\r\\n")
        self.assertEqual(out, "a\r\nb")

    def test_escape_sequences_in_inputs_left_alone(self):
        (out,) = SimpleMultiConcatText.execute(
            text1="C:\\new\\temp", text2="b", separator="\\n")
        self.assertEqual(out, "C:\\new\\temp\nb")

    def test_unescape_inputs(self):
        (out,) = SimpleMultiConcatText.execute(
            text1="a\\nb", text2="c\\td", separator=", ", unescape_inputs=True)
        self.assertEqual(out, "a\nb, c\td")
        # OFF by default
        (out,) = SimpleMultiConcatText.execute(text1="a\\nb", text2="c")
        self.assertEqual(out, "a\\nbc")

    def test_add_newline_skipped_when_no_inputs(self):
        (out,) = SimpleMultiConcatText.execute(add_newline=True)
        self.assertEqual(out, "")

    def test_add_newline_applied(self):
        (out,) = SimpleMultiConcatText.execute(text1="a", add_newline=True)
        self.assertEqual(out, "a\n")


class TestSimpleKeyValueJson(unittest.TestCase):
    def test_pairs_become_a_flat_object(self):
        import json
        (out,) = SimpleKeyValueJson.execute(
            key1="subject", value1="a cat", key2="style", value2="水彩画")
        self.assertEqual(out, '{"subject": "a cat", "style": "水彩画"}')
        self.assertEqual(json.loads(out), {"subject": "a cat", "style": "水彩画"})

    def test_empty_key_is_left_out_and_empty_value_is_kept(self):
        import json
        (out,) = SimpleKeyValueJson.execute(
            key1="a", value1="", key2="  ", value2="orphan", key3="c", value3="3")
        self.assertEqual(json.loads(out), {"a": "", "c": "3"})

    def test_skip_empty_values(self):
        import json
        (out,) = SimpleKeyValueJson.execute(
            key1="a", value1=" \n", key2="b", value2="x", skip_empty_values=True)
        self.assertEqual(json.loads(out), {"b": "x"})

    def test_special_characters_are_escaped(self):
        import json
        value = 'line1\nline2 "quoted" \\ end'
        (out,) = SimpleKeyValueJson.execute(key1="k", value1=value)
        self.assertEqual(json.loads(out), {"k": value})
        self.assertNotIn("\n", out)  # stays on one line

    def test_non_string_and_none_values(self):
        import json
        (out,) = SimpleKeyValueJson.execute(
            key1="n", value1=12, key2="none", value2=None)  # type: ignore[arg-type]
        self.assertEqual(json.loads(out), {"n": "12", "none": ""})

    def test_duplicate_key_takes_the_last_value(self):
        import json
        (out,) = SimpleKeyValueJson.execute(
            key1="a", value1="1", key2="b", value2="2", key3="a", value3="3")
        self.assertEqual(list(json.loads(out).items()), [("a", "3"), ("b", "2")])

    def test_pretty_and_nothing_filled_in(self):
        (out,) = SimpleKeyValueJson.execute(key1="a", value1="1", pretty=True)
        self.assertEqual(out, '{\n  "a": "1"\n}')
        (out,) = SimpleKeyValueJson.execute()
        self.assertEqual(out, "{}")

    def test_inputs_are_optional_text_fields_in_pair_order(self):
        spec = SimpleKeyValueJson.INPUT_TYPES()
        self.assertEqual(spec["required"], {})
        names = list(spec["optional"])
        self.assertEqual(names[:4], ["key1", "value1", "key2", "value2"])
        self.assertEqual(names[-2:], ["skip_empty_values", "pretty"])
        # Text fields, not wire-only slots: a value can be typed or wired.
        self.assertNotIn("forceInput", spec["optional"]["value1"][1])


class TestSimpleCastNumbersToString(unittest.TestCase):
    def test_numbers_are_joined_with_the_separator(self):
        (out,) = SimpleCastNumbersToString.execute(number1=1024, number2=768, separator="x")
        self.assertEqual(out, "1024x768")
        (out,) = SimpleCastNumbersToString.execute(number1=16, number2=9, separator=":")
        self.assertEqual(out, "16:9")
        (out,) = SimpleCastNumbersToString.execute(number1=1, number2=2, number3=3, number4=4)
        self.assertEqual(out, "1,2,3,4")

    def test_single_number_and_nothing_wired(self):
        (out,) = SimpleCastNumbersToString.execute(number3=42, separator="x")
        self.assertEqual(out, "42")
        (out,) = SimpleCastNumbersToString.execute()
        self.assertEqual(out, "")

    def test_unconnected_slots_are_skipped(self):
        (out,) = SimpleCastNumbersToString.execute(number1=1, number2=None, number4=0, separator=",")
        self.assertEqual(out, "1,0")

    def test_floats_drop_trailing_zeros(self):
        (out,) = SimpleCastNumbersToString.execute(
            number1=1.5, number2=2.0, number3=0.1 + 0.2, number4=-0.0, separator=":")
        self.assertEqual(out, "1.5:2:0.3:0")

    def test_max_decimals(self):
        (out,) = SimpleCastNumbersToString.execute(number1=3.14159, number2=7, max_decimals=2)
        self.assertEqual(out, "3.14,7")
        (out,) = SimpleCastNumbersToString.execute(number1=2.6, max_decimals=0)
        self.assertEqual(out, "3")
        # A tiny negative must not come out as "-0".
        (out,) = SimpleCastNumbersToString.execute(number1=-0.001, max_decimals=2)
        self.assertEqual(out, "0")

    def test_large_and_odd_values(self):
        fmt = SimpleCastNumbersToString.format_number
        self.assertEqual(fmt(2 ** 70), str(2 ** 70))
        self.assertEqual(fmt(1e20), "100000000000000000000")
        self.assertEqual(fmt(True), "1")
        self.assertEqual(fmt(" 12 "), "12")
        self.assertEqual(fmt("1.50"), "1.5")
        self.assertIsNone(fmt("abc"))
        self.assertIsNone(fmt(object()))
        self.assertEqual(fmt(float("nan")), "nan")

    def test_separator_escapes(self):
        (out,) = SimpleCastNumbersToString.execute(number1=1, number2=2, separator="\\n")
        self.assertEqual(out, "1\n2")
        (out,) = SimpleCastNumbersToString.execute(number1=1, number2=2, separator="")
        self.assertEqual(out, "12")

    def test_number_inputs_are_wire_only_union_slots(self):
        spec = SimpleCastNumbersToString.INPUT_TYPES()
        names = list(spec["optional"])
        self.assertEqual(names, ["number1", "number2", "number3", "number4",
                                 "separator", "max_decimals"])
        for i in range(1, 5):
            io_type, opts = spec["optional"][f"number{i}"]
            self.assertEqual(io_type, "INT,FLOAT")
            self.assertTrue(opts["forceInput"])


class TestGetFirstWord(unittest.TestCase):
    def test_literal_split(self):
        (out,) = GetFirstWord.execute(text="hello, world", stop_word=",")
        self.assertEqual(out, "hello")

    def test_empty_stop_word_returns_whole(self):
        (out,) = GetFirstWord.execute(text="hello world", stop_word="")
        self.assertEqual(out, "hello world")

    def test_literal_escape_expansion(self):
        (out,) = GetFirstWord.execute(text="a\nb", stop_word="\\n")
        self.assertEqual(out, "a")

    def test_regex_mode(self):
        (out,) = GetFirstWord.execute(text="abc123def", stop_word=r"\d+", use_regex=True)
        self.assertEqual(out, "abc")

    def test_regex_invalid_falls_through(self):
        (out,) = GetFirstWord.execute(text="abc", stop_word="[", use_regex=True)
        self.assertEqual(out, "abc")

    def test_trim(self):
        (out,) = GetFirstWord.execute(text="  hi  , x", stop_word=",", trim=True)
        self.assertEqual(out, "hi")

    def test_no_trim(self):
        (out,) = GetFirstWord.execute(text="  hi , x", stop_word=",", trim=False)
        self.assertEqual(out, "  hi ")

    def test_remove_invalid_filename_chars(self):
        (out,) = GetFirstWord.execute(
            text='a<b>c:d', stop_word="\0", remove_invalid_filename_chars=True)
        self.assertEqual(out, "abcd")

    def test_trailing_dot_space_stripped(self):
        (out,) = GetFirstWord.execute(
            text="name. ", stop_word="\0", remove_invalid_filename_chars=True)
        self.assertEqual(out, "name")

    def test_add_trailing_slash_on_nonempty(self):
        (out,) = GetFirstWord.execute(text="folder, x", stop_word=",", add_trailing_slash=True)
        self.assertEqual(out, "folder/")

    def test_add_trailing_slash_skipped_when_empty(self):
        (out,) = GetFirstWord.execute(text=", x", stop_word=",", add_trailing_slash=True)
        self.assertEqual(out, "")

    def test_non_string_text_coerced(self):
        (out,) = GetFirstWord.execute(text=None, stop_word=",")  # type: ignore[arg-type]
        self.assertEqual(out, "")


class TestGetFirstWordList(unittest.TestCase):
    def test_basic_list(self):
        text, lst = GetFirstWordList.execute(
            items=["a, x", "b, y"], stop_word=",", text_separator=" | ")
        self.assertEqual(lst, ["a", "b"])
        self.assertEqual(text, "a | b")

    def test_none_items_becomes_empty(self):
        text, lst = GetFirstWordList.execute(items=None)
        self.assertEqual(lst, [])
        self.assertEqual(text, "")

    def test_tuple_coerced(self):
        _, lst = GetFirstWordList.execute(items=("a, x", "b, y"), stop_word=",")
        self.assertEqual(lst, ["a", "b"])

    def test_bare_string_coerced_to_single_item(self):
        _, lst = GetFirstWordList.execute(items="a, x", stop_word=",")
        self.assertEqual(lst, ["a"])

    def test_none_elements_skipped(self):
        _, lst = GetFirstWordList.execute(items=["a, x", None, "b, y"], stop_word=",")
        self.assertEqual(lst, ["a", "b"])

    def test_non_string_elements_coerced(self):
        _, lst = GetFirstWordList.execute(items=[123], stop_word=",")
        self.assertEqual(lst, ["123"])


class TestPromptTabs(unittest.TestCase):
    def test_active_label(self):
        data = '{"tabs":[{"name":"T1"},{"name":"T2"}],"active":1}'
        text, label = PromptTabs.execute(text="body", tabs_data=data)
        self.assertEqual(text, "body")
        self.assertEqual(label, "T2")

    def test_malformed_json_empty_label(self):
        text, label = PromptTabs.execute(text="body", tabs_data="not json")
        self.assertEqual(text, "body")
        self.assertEqual(label, "")

    def test_missing_tabs_data_empty_label(self):
        _, label = PromptTabs.execute(text="body", tabs_data="")
        self.assertEqual(label, "")

    def test_active_out_of_range(self):
        data = '{"tabs":[{"name":"T1"}],"active":5}'
        _, label = PromptTabs.execute(text="x", tabs_data=data)
        self.assertEqual(label, "")


class TestPromptTabsTranslate(unittest.TestCase):
    def test_passthrough_and_label(self):
        data = '{"tabs":[{"name":"JP","source":"猫","translated":"cat"}],"active":0}'
        source, translated, label = PromptTabsTranslate.execute(
            text="猫", translated="cat", tabs_data=data)
        self.assertEqual(source, "猫")
        self.assertEqual(translated, "cat")
        self.assertEqual(label, "JP")

    def test_non_string_coerced(self):
        source, translated, _ = PromptTabsTranslate.execute(
            text=None, translated=False, tabs_data="")  # type: ignore[arg-type]
        self.assertEqual(source, "")
        self.assertEqual(translated, "")


class TestNodeValueTemplate(unittest.TestCase):
    def test_passthrough(self):
        # Backend is a pure pass-through; token resolution happens in the frontend.
        (out,) = NodeValueTemplate.execute(template="%KSampler.seed%/img")
        self.assertEqual(out, "%KSampler.seed%/img")

    def test_non_string_coerced(self):
        (out,) = NodeValueTemplate.execute(template=123)  # type: ignore[arg-type]
        self.assertEqual(out, "")

    def test_on_missing_is_frontend_only(self):
        # The mode is applied by the frontend resolver; the backend accepts
        # it and still passes the template through untouched.
        for mode in NodeValueTemplate._ON_MISSING_OPTIONS:
            (out,) = NodeValueTemplate.execute(
                template="%Gone.seed%/img", on_missing=mode)
            self.assertEqual(out, "%Gone.seed%/img")
        self.assertIn("on_missing", NodeValueTemplate.INPUT_TYPES()["optional"])

    def test_missing_sentinel_stops_the_job(self):
        # "Error" mode: the frontend sends the sentinel + unresolved tokens.
        payload = (NodeValueTemplate._MISSING_SENTINEL
                   + "%Gone.seed%\x01%KSampler.nope%")
        with self.assertRaises(RuntimeError) as cm:
            NodeValueTemplate.execute(template=payload)
        self.assertIn("%Gone.seed%, %KSampler.nope%", str(cm.exception))


class _FakePlamoRuntime:
    """Stand-in for nodes._PlamoRuntime: records every translate() call and
    returns "[lang]" + text so segment order / whitespace can be asserted."""

    def __init__(self, fn=None):
        self.calls = []
        self.fn = fn or (lambda text, lang: f"[{lang}]{text}")
        self.model = object()

    def translate(self, text, target_lang, form=None, max_new_tokens=512):
        self.calls.append((text, target_lang, form, int(max_new_tokens)))
        return self.fn(text, target_lang)

    def unload(self):
        self.model = None


class TestPlamoTranslateF(unittest.TestCase):
    """Backend logic only — the model is replaced by _FakePlamoRuntime, so no
    download / torch / transformers is needed."""

    def setUp(self):
        self.rt = _FakePlamoRuntime()
        self.unloads = []
        self._orig_get = nodes._plamo_get_runtime
        self._orig_unload = nodes._plamo_unload_runtime
        nodes._plamo_get_runtime = lambda device="auto": self.rt
        nodes._plamo_unload_runtime = lambda: self.unloads.append(True)
        nodes._PLAMO_CACHE.clear()

    def tearDown(self):
        nodes._plamo_get_runtime = self._orig_get
        nodes._plamo_unload_runtime = self._orig_unload
        nodes._PLAMO_CACHE.clear()

    def run_node(self, text, **kw):
        out = PlamoTranslate_F.execute(text=text, **kw)
        return out["result"]

    def test_empty_source_returns_empty_without_loading(self):
        loaded = []
        nodes._plamo_get_runtime = lambda device="auto": loaded.append(1) or self.rt
        self.assertEqual(self.run_node("   \n"), ("   \n", ""))
        self.assertEqual(loaded, [])
        self.assertEqual(self.rt.calls, [])

    def test_ui_payload_mirrors_translation(self):
        out = PlamoTranslate_F.execute(text="hello", target_language="Japanese")
        self.assertEqual(out["result"], ("hello", "[ja]hello"))
        self.assertEqual(out["ui"], {"translated": ["[ja]hello"]})

    def test_target_language_codes(self):
        for label, code in (
            ("Japanese", "ja"),
            ("English", "en"),
            ("Chinese (Simplified)", "zh-hans"),
            ("Chinese (Traditional)", "zh-hant"),
        ):
            self.rt.calls.clear()
            nodes._PLAMO_CACHE.clear()
            self.run_node("x", target_language=label)
            self.assertEqual(self.rt.calls[0][1], code, label)

    def test_japanese_form_only_for_japanese_target(self):
        self.run_node("x", target_language="Japanese", japanese_form="Polite (です・ます)")
        self.assertEqual(self.rt.calls[-1][2], "polite")
        self.run_node("y", target_language="Japanese", japanese_form="Plain (だ・である)")
        self.assertEqual(self.rt.calls[-1][2], "plain")
        self.run_node("z", target_language="Japanese", japanese_form="Default")
        self.assertIsNone(self.rt.calls[-1][2])
        # The chat template rejects `form` unless target_lang is ja.
        self.run_node("w", target_language="English", japanese_form="Polite (です・ます)")
        self.assertIsNone(self.rt.calls[-1][2])

    def test_max_new_tokens_forwarded(self):
        self.run_node("x", max_new_tokens=77)
        self.assertEqual(self.rt.calls[0][3], 77)

    def test_d_tags_excluded_and_restored_in_place(self):
        text = "A woman <d>standing, neon</d> looks at you.\n<d>shallow dof</d>\nThe end"
        _, translated = self.run_node(text, target_language="Japanese",
                                      d_tag_mode="Exclude and restore")
        # Only the text OUTSIDE the blocks reaches the model...
        self.assertEqual([c[0] for c in self.rt.calls],
                         ["A woman", "looks at you.", "The end"])
        # ...and the blocks come back verbatim, in place, with the surrounding
        # whitespace / newlines intact.
        self.assertEqual(
            translated,
            "[ja]A woman <d>standing, neon</d> [ja]looks at you.\n<d>shallow dof</d>\n[ja]The end",
        )

    def test_d_tags_blank_gaps_do_not_call_the_model(self):
        text = "<d>a</d>\n\n<d>b</d>"
        _, translated = self.run_node(text, d_tag_mode="Exclude and restore")
        self.assertEqual(self.rt.calls, [])
        self.assertEqual(translated, text)

    def test_d_tags_case_insensitive_and_multiline(self):
        text = "x <D>line1\nline2</D> y"
        _, translated = self.run_node(text, d_tag_mode="Exclude and restore")
        self.assertEqual([c[0] for c in self.rt.calls], ["x", "y"])
        self.assertEqual(translated, "[en]x <D>line1\nline2</D> [en]y")

    def test_d_tags_removed(self):
        # The blocks are dropped; the whitespace around them is left alone.
        _, translated = self.run_node("A <d>x</d> B <d>y</d>", d_tag_mode="Remove")
        self.assertEqual([c[0] for c in self.rt.calls], ["A  B"])
        self.assertEqual(translated, "[en]A  B ")

    def test_d_tags_translated_as_text(self):
        text = "A <d>x</d> B"
        _, translated = self.run_node(text, d_tag_mode="Translate as text")
        self.assertEqual([c[0] for c in self.rt.calls], [text])
        self.assertEqual(translated, "[en]" + text)

    def test_unclosed_d_tag_is_plain_text(self):
        text = "A <d>x B"
        self.run_node(text, d_tag_mode="Exclude and restore")
        self.assertEqual([c[0] for c in self.rt.calls], [text])

    def test_leading_and_trailing_whitespace_preserved(self):
        _, translated = self.run_node("\n  hello world \n\n")
        self.assertEqual(self.rt.calls[0][0], "hello world")
        self.assertEqual(translated, "\n  [en]hello world \n\n")

    def test_reserved_pfml_tokens_are_neutralized(self):
        self.run_node("say <|plamo:tag|> please")
        self.assertNotIn("<|plamo:", self.rt.calls[0][0])
        self.assertIn("plamo", self.rt.calls[0][0])

    def test_cache_hit_skips_the_model(self):
        self.assertEqual(self.run_node("same text")[1], "[en]same text")
        self.assertEqual(len(self.rt.calls), 1)
        # Same text + settings → served from the LRU, no new call.
        self.assertEqual(self.run_node("same text")[1], "[en]same text")
        self.assertEqual(len(self.rt.calls), 1)
        # Any setting that changes the translation is part of the key.
        self.run_node("same text", target_language="Japanese")
        self.assertEqual(len(self.rt.calls), 2)
        self.run_node("same text", d_tag_mode="Remove")
        self.assertEqual(len(self.rt.calls), 3)
        self.run_node("same text", max_new_tokens=9)
        self.assertEqual(len(self.rt.calls), 4)
        # use_cache=False bypasses the lookup (but still stores the result).
        self.run_node("same text", use_cache=False)
        self.assertEqual(len(self.rt.calls), 5)

    def test_cache_hit_does_not_load_the_model(self):
        self.run_node("warm")
        loaded = []
        nodes._plamo_get_runtime = lambda device="auto": loaded.append(1) or self.rt
        self.run_node("warm")
        self.assertEqual(loaded, [])

    def test_unload_after(self):
        self.run_node("x", unload_after=False)
        self.assertEqual(self.unloads, [])
        self.run_node("y", unload_after=True)
        self.assertEqual(self.unloads, [True])

    def test_runtime_error_is_wrapped_and_still_unloads(self):
        def boom(text, lang):
            raise ValueError("kaboom")
        self.rt.fn = boom
        with self.assertRaises(RuntimeError) as cm:
            self.run_node("x", unload_after=True)
        self.assertIn("[PlamoTranslate-F]", str(cm.exception))
        self.assertIn("ValueError: kaboom", str(cm.exception))
        self.assertEqual(self.unloads, [True])
        # Nothing was cached for the failed text.
        self.assertEqual(len(nodes._PLAMO_CACHE), 0)

    def test_oom_hint(self):
        def boom(text, lang):
            raise RuntimeError("CUDA out of memory. Tried to allocate 2 GiB")
        self.rt.fn = boom
        with self.assertRaises(RuntimeError) as cm:
            self.run_node("x")
        self.assertIn("VRAM", str(cm.exception))
        self.assertIn("`cpu`", str(cm.exception))

    def test_broken_dist_info_is_found(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "numpy-2.3.2.dist-info"))          # broken
            good = os.path.join(tmp, "numpy-2.5.5.dist-info")
            os.mkdir(good)
            with open(os.path.join(good, "METADATA"), "w") as f:
                f.write("Name: numpy\n")
            os.mkdir(os.path.join(tmp, "unrelated-1.0.dist-info"))        # not ours
            found = nodes._plamo_broken_dist_info(search_paths=[tmp, tmp, "", "no-such-dir"])
        self.assertEqual([os.path.basename(p) for p in found], ["numpy-2.3.2.dist-info"])

    def test_env_hint_for_version_check_error(self):
        orig = nodes._plamo_broken_dist_info
        try:
            nodes._plamo_broken_dist_info = lambda *a, **k: ["X/numpy-2.3.2.dist-info"]
            hint = nodes._plamo_env_hint(ValueError(
                "Unable to compare versions for numpy>=1.17: need=1.17 found=None."))
            self.assertIn("METADATA", hint)
            self.assertIn("X/numpy-2.3.2.dist-info", hint)
            nodes._plamo_broken_dist_info = lambda *a, **k: []
            # Version-check error without a folder we can name: generic advice.
            self.assertIn("--force-reinstall", nodes._plamo_env_hint(
                ValueError("Unable to compare versions for numpy>=1.17")))
            # An unrelated error in a healthy environment: no hint.
            self.assertEqual(nodes._plamo_env_hint(ValueError("kaboom")), "")
        finally:
            nodes._plamo_broken_dist_info = orig

    def test_import_failure_is_explained(self):
        # transformers refusing to import with a non-ImportError must come out
        # as our bilingual error, not as a bare ValueError.
        orig_get, orig_scan = nodes._plamo_get_runtime, nodes._plamo_broken_dist_info
        orig_rt = nodes._PLAMO_RUNTIME
        saved = sys.modules.get("transformers", None)
        had = "transformers" in sys.modules

        class _Boom:
            def find_spec(self, name, path=None, target=None):
                if name == "transformers":
                    raise ValueError(
                        "Unable to compare versions for numpy>=1.17: need=1.17 found=None.")
                return None

        finder = _Boom()
        try:
            nodes._plamo_get_runtime = self._orig_get
            nodes._PLAMO_RUNTIME = None
            nodes._plamo_broken_dist_info = lambda *a, **k: ["X/numpy-2.3.2.dist-info"]
            sys.modules.pop("transformers", None)
            sys.meta_path.insert(0, finder)
            with self.assertRaises(RuntimeError) as cm:
                nodes._plamo_get_runtime("cpu")
        finally:
            sys.meta_path.remove(finder)
            if had:
                sys.modules["transformers"] = saved
            nodes._plamo_get_runtime, nodes._plamo_broken_dist_info = orig_get, orig_scan
            nodes._PLAMO_RUNTIME = orig_rt
        text = str(cm.exception)
        self.assertIn("[PlamoTranslate-F]", text)
        self.assertIn("X/numpy-2.3.2.dist-info", text)
        self.assertIn("found=None", text)

    def test_lru_evicts_oldest(self):
        lru = nodes._PlamoLRU(2)
        lru.put("a", 1)
        lru.put("b", 2)
        lru.get("a")          # a is now the most recent
        lru.put("c", 3)       # evicts b
        self.assertEqual(lru.get("b"), None)
        self.assertEqual(lru.get("a"), 1)
        self.assertEqual(lru.get("c"), 3)
        self.assertEqual(len(lru), 2)

    def test_numba_stub_lets_the_tokenizer_code_import(self):
        # The model's tokenizer does `from numba import njit` at import time.
        # With the stub, that import succeeds, @njit is a no-op, and
        # numba.typed.Dict is a plain dict — and sys.modules is restored.
        import sys
        import tempfile
        src = (
            "from numba import njit\n"
            "from numba.core import types\n"
            "from numba.typed import Dict\n"
            "@njit\n"
            "def f(x):\n"
            "    return x + 1\n"
            "D = Dict.empty(key_type=types.int64, value_type=types.int32)\n"
            "D[1] = 2\n"
        )
        before = sys.modules.get("numba")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "fake_tok.py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(src)
            mod = nodes._plamo_import_file("ppf_test_fake_tok", path, numba_stub=True)
        self.assertEqual(mod.f(1), 2)
        self.assertEqual(dict(mod.D), {1: 2})
        self.assertIs(sys.modules.get("numba"), before)

    def test_generation_cache_reaches_the_model_under_either_name(self):
        # transformers 5.27 hands the KV cache to prepare_inputs_for_generation
        # as `cache`; the checkpoint's code only reads `past_key_values`. When
        # the cache is dropped the output is one word repeated to max length.
        class FakeModel:
            def prepare_inputs_for_generation(self, input_ids, past_key_values=None,
                                              attention_mask=None, **kwargs):
                return {"past": past_key_values, "extra": kwargs}

        nodes._plamo_patch_cache_kwarg(FakeModel)
        nodes._plamo_patch_cache_kwarg(FakeModel)  # second call must not double-wrap
        m = FakeModel()
        new = m.prepare_inputs_for_generation([1], cache="C", use_cache=True)
        self.assertEqual(new["past"], "C")
        self.assertEqual(new["extra"], {"use_cache": True})
        old = m.prepare_inputs_for_generation([1], past_key_values="P")
        self.assertEqual(old["past"], "P")
        self.assertIsNone(m.prepare_inputs_for_generation([1])["past"])
        # generate() checks kwargs against this signature, so it must survive.
        import inspect
        params = inspect.signature(FakeModel.prepare_inputs_for_generation).parameters
        self.assertIn("attention_mask", params)

    def test_model_dir_completeness_check(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(nodes._plamo_is_complete(d))
            for name in nodes._PLAMO_REQUIRED_FILES:
                with open(os.path.join(d, name), "w") as f:
                    f.write("x")
            self.assertTrue(nodes._plamo_is_complete(d))
            # A complete directory is returned without any download attempt.
            self.assertEqual(nodes._plamo_ensure_model(d), d)

    def test_http_loggers_quiet_only_during_download(self):
        import logging
        httpx_log = logging.getLogger("httpx")
        previous = httpx_log.level
        httpx_log.setLevel(logging.INFO)
        try:
            with nodes._plamo_quiet_http_logs():
                self.assertEqual(httpx_log.level, logging.WARNING)
            # Restored afterwards, so the rest of ComfyUI is unaffected.
            self.assertEqual(httpx_log.level, logging.INFO)
        finally:
            httpx_log.setLevel(previous)

    # --- Live route (POST /promptpalette_f/plamo_translate) ---------------

    def live(self, data):
        import asyncio
        return asyncio.run(nodes._plamo_live_translate(data))

    def test_live_translates_with_the_same_logic_and_cache(self):
        out = self.live({"text": "A <d>x</d> B", "target_language": "Japanese"})
        self.assertEqual(out, {"translated": "[ja]A <d>x</d> [ja]B"})
        # The graph run of the same text is then served from the shared LRU.
        calls = len(self.rt.calls)
        self.assertEqual(
            self.run_node("A <d>x</d> B", target_language="Japanese")[1],
            "[ja]A <d>x</d> [ja]B",
        )
        self.assertEqual(len(self.rt.calls), calls)

    def test_live_blank_text_does_not_load_the_model(self):
        loaded = []
        nodes._plamo_get_runtime = lambda device="auto": loaded.append(1) or self.rt
        self.assertEqual(self.live({"text": "  \n"}), {"translated": ""})
        self.assertEqual(self.live({}), {"translated": ""})
        self.assertEqual(self.live(None), {"translated": ""})
        self.assertEqual(loaded, [])

    def test_live_never_unloads(self):
        # unload_after is ignored by Live (it would reload on every pause).
        self.live({"text": "x", "unload_after": True})
        self.assertEqual(self.unloads, [])

    def test_live_error_is_returned_not_raised(self):
        def boom(text, lang):
            raise ValueError("kaboom")
        self.rt.fn = boom
        out = self.live({"text": "x"})
        self.assertIn("[PlamoTranslate-F]", out["error"])
        self.assertIn("kaboom", out["error"])

    def test_live_bad_settings_fall_back_to_defaults(self):
        self.live({"text": "x", "max_new_tokens": "junk", "device": 5})
        self.assertEqual(self.rt.calls[0][3], 512)
        self.rt.calls.clear()
        self.live({"text": "y", "max_new_tokens": 999999})
        self.assertEqual(self.rt.calls[0][3], 4096)

    def test_live_waits_while_a_job_runs_and_the_model_is_not_loaded(self):
        orig_running, orig_loaded = nodes._plamo_job_running, nodes._plamo_is_loaded
        try:
            nodes._plamo_job_running = lambda: True
            nodes._plamo_is_loaded = lambda: False
            self.assertEqual(self.live({"text": "x"}), {"busy": True})
            self.assertEqual(self.rt.calls, [])
            # Already loaded -> no free_memory() needed, so it may translate.
            nodes._plamo_is_loaded = lambda: True
            self.assertEqual(self.live({"text": "x"}), {"translated": "[en]x"})
        finally:
            nodes._plamo_job_running, nodes._plamo_is_loaded = orig_running, orig_loaded

    def test_live_unload_route(self):
        import asyncio
        self.assertEqual(asyncio.run(nodes._plamo_live_unload()), {"ok": True})
        self.assertEqual(self.unloads, [True])

    def test_input_order_is_stable(self):
        # New optional inputs must be appended, never inserted (widgets_values
        # is index-based in saved workflows).
        spec = PlamoTranslate_F.INPUT_TYPES()
        self.assertEqual(list(spec["required"]), ["text", "target_language"])
        self.assertEqual(
            list(spec["optional"]),
            ["d_tag_mode", "japanese_form", "max_new_tokens", "use_cache", "unload_after", "device"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
