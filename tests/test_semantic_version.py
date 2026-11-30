import json

import pytest

from fbclient.common_types import FBUser
from fbclient.evaluator import REASON_FALLTHROUGH, REASON_RULE_MATCH, Evaluator
from fbclient.semantic_version import (
    SEMVER_OPERATORS,
    SemanticVersion,
    match_semantic_version,
)

VALID = [
    "1.2",
    "0",
    "4-beta.1",
    "4+build.2",
    "4-beta.1+build.2",
    "4.2-beta+build",
    "1.2.3",
    "1.2.3-beta.2+build.01",
    "1.2.3-01a",
    "1.2-beta",
    "1.0.0--",
    "1.0.0+01",
    "1" * 5000,
]
INVALID = [
    None,
    "",
    "invalid",
    "04",
    "4.",
    "4..0",
    "4.01",
    "4-01",
    "4-",
    "4+",
    "4-beta..1",
    "4+build..1",
    "4\n",
    "1.2.3.4",
    "v1.2.3",
    " 1.2.3",
    "1.2.3 ",
    "^1.2.3",
    "01.2.3",
    "１.2.3",
    "1.2.03",
    "1.0.0-a_1",
    "1.0.0+a+b",
    "1.0.0-β",
    4,
    True,
    [],
    {},
]


@pytest.mark.parametrize("value", VALID)
def test_valid_versions(value):
    assert SemanticVersion.parse(value) is not None


@pytest.mark.parametrize("value", INVALID)
def test_invalid_versions(value):
    assert SemanticVersion.parse(value) is None


COMPARISONS = [
    ("4", "4.0.0", 0),
    ("4.0", "4", 0),
    ("4-beta.1", "4.0.0-beta.1", 0),
    ("4+build.2", "4.0.0", 0),
    ("4.2-beta+build", "4.2.0-beta", 0),
    ("4-beta.1", "4", -1),
    ("4", "3.99.99", 1),
    ("1.10.0", "1.9.0", 1),
    ("1.2.0-beta.2", "1.2.0-beta.10", -1),
    ("1.3.0-beta.1", "1.2.0", 1),
    ("1.2.0-1", "1.2.0-alpha", -1),
    ("1.2.0-alpha", "1.2.0-alpha.1", -1),
    ("1.2.0-A", "1.2.0-a", -1),
    ("99999999999999999999.0.0", "99999999999999999998.0.0", 1),
    ("1.0.0+build.1", "1.0.0+build.2", 0),
    ("1" * 5000, "9" * 4999, 1),
    ("1-" + "1" * 5000, "1-" + "9" * 4999, 1),
]


def matches(op, user_value, rule_value):
    user = FBUser("semver-user", "SemVer", appVersion=user_value)
    return Evaluator(lambda _: None, lambda _: None)._process_condition(
        user, {"property": "appVersion", "op": op, "value": rule_value}
    )


@pytest.mark.parametrize("left,right,expected", COMPARISONS)
def test_comparison_and_operator_dispatch(left, right, expected):
    a, b = SemanticVersion.parse(left), SemanticVersion.parse(right)
    assert a.compare(b) == expected
    assert b.compare(a) == -expected
    for op, result in (
        ("SemVerLessThan", expected < 0),
        ("SemVerLessEqualThan", expected <= 0),
        ("SemVerBiggerThan", expected > 0),
        ("SemVerBiggerEqualThan", expected >= 0),
        ("SemVerIsOneOf", expected == 0),
        ("SemVerNotOneOf", expected != 0),
    ):
        rule = json.dumps([right]) if "OneOf" in op else right
        assert matches(op, left, rule) is result


def test_semver_precedence_chain():
    versions = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
    ]
    for index, left in enumerate(versions):
        for right in versions[index + 1 :]:
            assert matches("SemVerLessThan", left, right)


@pytest.mark.parametrize("op", sorted(SEMVER_OPERATORS))
@pytest.mark.parametrize("value", INVALID)
def test_invalid_values_never_match(op, value):
    rule = '["4"]' if "OneOf" in op else "4"
    assert not match_semantic_version(op, value, rule)
    # FBUser intentionally converts numeric attributes to strings.
    if value != 4:
        assert not matches(op, value, rule)
    invalid_rule = json.dumps([value]) if "OneOf" in op else value
    assert not matches(op, "4", invalid_rule)


@pytest.mark.parametrize("op", ["SemVerIsOneOf", "SemVerNotOneOf"])
@pytest.mark.parametrize(
    "rule",
    [
        "[]",
        "null",
        "[1]",
        "[null]",
        '["4", "bad"]',
        '["bad", "4"]',
        "bad",
        '"4"',
        '{"4": true}',
        "[true]",
        "[[]]",
        "[{}]",
        '["4",]',
        None,
        [],
        4,
    ],
)
def test_invalid_lists_never_match(op, rule):
    assert not matches(op, "4", rule)


@pytest.mark.parametrize("value,expected", [("4.0.0+build", True), ("5", False)])
def test_list_membership(value, expected):
    rule = json.dumps(["3.0.0"] * 101 + ["4"])
    assert matches("SemVerIsOneOf", value, rule) is expected
    assert matches("SemVerNotOneOf", value, rule) is not expected


@pytest.mark.parametrize("op", ["", "IsOneOf", "NotOneOf"])
@pytest.mark.parametrize("version,in_segment", [("4.2", True), ("3", False)])
@pytest.mark.parametrize("negative", [False, True])
def test_segment_property_takes_precedence_over_operator(
    op, version, in_segment, negative
):
    segment = {
        "included": [],
        "excluded": [],
        "rules": [
            {
                "conditions": [
                    {
                        "property": "appVersion",
                        "op": "SemVerIsOneOf",
                        "value": '["4.2"]',
                    }
                ]
            }
        ],
    }
    evaluator = Evaluator(lambda _: None, lambda _: segment)
    condition = {
        "property": "User is not in segment" if negative else "User is in segment",
        "op": op,
        "value": '["version-segment"]',
    }
    user = FBUser("test-user", "Test", appVersion=version)
    assert evaluator._process_condition(user, condition) is (
        not in_segment if negative else in_segment
    )


@pytest.mark.parametrize(
    "version,expected",
    [
        ("3.9.9", False),
        ("4", True),
        ("4.2-beta.1", True),
        ("4.2+build.2", True),
        ("5", False),
        ("v4", False),
        (None, False),
    ],
)
@pytest.mark.parametrize("through_segment", [False, True])
def test_flag_and_segment_evaluation(version, expected, through_segment):
    conditions = [
        {"property": "appVersion", "op": "SemVerBiggerEqualThan", "value": "4"},
        {"property": "appVersion", "op": "SemVerLessThan", "value": "5"},
    ]
    segment = {"included": [], "excluded": [], "rules": [{"conditions": conditions}]}
    if through_segment:
        conditions = [
            {
                "property": "User is in segment",
                "op": "IsOneOf",
                "value": '["version-segment"]',
            }
        ]
    flag = {
        "key": "semver",
        "name": "SemVer",
        "isEnabled": True,
        "variationType": "boolean",
        "variationMap": {"yes": "true", "no": "false"},
        "targetUsers": [],
        "rules": [
            {"conditions": conditions, "variations": [{"id": "yes", "rollout": [0, 1]}]}
        ],
        "fallthrough": {"variations": [{"id": "no", "rollout": [0, 1]}]},
    }
    evaluator = Evaluator(
        lambda _: flag, lambda key: segment if key == "version-segment" else None
    )
    result = evaluator.evaluate(
        flag, FBUser("semver-user", "SemVer", appVersion=version)
    )
    assert result.value == ("true" if expected else "false")
    assert result.reason == (REASON_RULE_MATCH if expected else REASON_FALLTHROUGH)
