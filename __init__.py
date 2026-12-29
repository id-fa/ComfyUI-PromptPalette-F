# ComfyUI-PromptPalette-F Custom Node
# Temporarily using V1 API only until V3 web_directory issue is resolved
#
# NODE_CLASS_MAPPINGS / NODE_DISPLAY_NAME_MAPPINGS are written out here as
# plain dict literals ON PURPOSE: ComfyUI Manager's crawler reads this file as
# text (it does not import it), so a re-export from nodes.py is invisible to it.
# Keep both dicts in sync with the ones in nodes.py
# (tests/test_nodes.py::TestStaticInitMappings checks this).

from .nodes import (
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
    MetadataViewer_F,
    WEB_DIRECTORY,
)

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

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
