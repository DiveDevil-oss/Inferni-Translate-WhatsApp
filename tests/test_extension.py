"""The Chrome extension must never send to the wrong chat, or send English that was not translated."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
PL = "Będę o 7 😊"
EXPECTED = {
    "normal_send": [["Mum", PL]],
    "emoji_shown_as_picture": [["Mum", "Będę o 7 "]],
    "chat_switched_while_translating": [[], "Draft for boss"],
    "same_box_reused_for_other_chat": [[], "Love you"],
    "chat_switched_while_pasting": [[], "Draft for boss"],
    "message_edited_while_translating": [[], "See you at 8"],
    "box_still_english": [[], "Love you"],
    "box_holds_a_mix": [],
    "second_way_of_typing_works": [["Mum", PL]],
    "translator_off_keeps_message": [[], "Love you"],
    "only_their_language_goes_out_untouched": [["Będę jutro", "Tak, wiem że to jutro"],
                                               ["Ja", "Love you", "u comin l8r", "co-op?", "What does nie ma mean", "Ich bin heute da"]],
    "typing_wakes_the_ai_once": [0, 1],
    "idea_sends_in_its_chat": [["Mum", "Kocham cię"]],
    "idea_never_goes_to_another_chat": [],
}


@pytest.fixture(scope="module")
def results():
    if not NODE:
        pytest.skip("Node.js is not installed")
    out = subprocess.run([NODE, str(Path(__file__).with_name("content_harness.js"))],
                         capture_output=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.parametrize("case", EXPECTED)
def test_sending(results, case):
    assert results[case] == EXPECTED[case]
