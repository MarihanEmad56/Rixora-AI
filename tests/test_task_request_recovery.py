from app.agent.brain import _build_tools, _explicit_task_quantity


def test_housekeeping_quantity_defaults_to_one_when_guest_did_not_specify_count():
    assert _explicit_task_quantity("Please bring a towel", proposed=2) == 1
    assert _explicit_task_quantity("عايز فوطة", proposed=2) == 1


def test_housekeeping_quantity_uses_explicit_english_count():
    assert _explicit_task_quantity("Please bring 2 towels", proposed=1) == 2
    assert _explicit_task_quantity("Please bring three towels", proposed=1) == 3


def test_housekeeping_quantity_uses_explicit_arabic_count():
    assert _explicit_task_quantity("عايز ٢ فوطة", proposed=1) == 2
    assert _explicit_task_quantity("عايز فوطتين", proposed=1) == 2


def test_room_number_is_not_mistaken_for_requested_quantity():
    assert _explicit_task_quantity("I am in room 2. Please bring a towel", proposed=2) == 1


def test_create_task_tool_has_separate_quantity_field_without_biased_example():
    tool = _build_tools("en", {"allow_housekeeping": True})[0]["function"]
    properties = tool["parameters"]["properties"]
    assert properties["quantity"]["default"] == 1
    assert properties["quantity"]["minimum"] == 1
    assert "quantity" not in tool["parameters"]["required"]
    assert "2 towels" not in properties["summary"]["description"]
