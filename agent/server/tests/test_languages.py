import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from agent import LANGUAGES  # noqa: E402
from mcp_config import FACTORY_TOOLS  # noqa: E402


def test_every_language_has_the_same_rules_about_the_same_tools():
    assert set(LANGUAGES) == {"ko", "en", "zh"}
    for code, speech in LANGUAGES.items():
        assert speech["asr"] and speech["greeting"] and speech["keywords"], code
        for tool in FACTORY_TOOLS:
            assert tool in speech["instructions"], (code, tool)
        assert "{" not in speech["instructions"], code  # every placeholder was filled in
