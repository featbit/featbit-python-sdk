"""SemVer precedence with omitted minor/patch components defaulting to zero."""

import json
import re
from typing import Optional

SEMVER_OPERATORS = frozenset(
    (
        "SemVerIsOneOf",
        "SemVerNotOneOf",
        "SemVerLessThan",
        "SemVerLessEqualThan",
        "SemVerBiggerThan",
        "SemVerBiggerEqualThan",
    )
)

_NUMBER = re.compile(r"0|[1-9][0-9]*")
_IDENTIFIER = re.compile(r"[0-9A-Za-z-]+")


class SemanticVersion:
    """Parses and compares versions using SemVer 2.0 rules.

    As an extension to the standard, missing minor and patch numbers default to
    zero, including versions with suffixes: "4-beta.1" becomes "4.0.0-beta.1".
    See https://semver.org/, especially section 11 for version comparison rules.
    """

    def __init__(self, components: list[str], prerelease: list[str]):
        # Major, minor and patch components, e.g. "4.2" becomes ["4", "2", "0"].
        self.components = components
        # Dot-separated pre-release identifiers, e.g. "beta.1" becomes ["beta", "1"];
        # empty for a release without a pre-release suffix.
        self.prerelease = prerelease

    @classmethod
    def parse(cls, value: object) -> Optional["SemanticVersion"]:
        if not isinstance(value, str) or not value:
            return None
        # Validate build metadata, but do not retain it: it does not affect precedence.
        core, build_separator, build = value.partition("+")
        if build_separator and not all(
            _IDENTIFIER.fullmatch(part) for part in build.split(".")
        ):
            return None
        core, prerelease_separator, suffix = core.partition("-")
        components = core.split(".")
        if len(components) > 3 or not all(
            _NUMBER.fullmatch(part) for part in components
        ):
            return None
        prerelease = suffix.split(".") if prerelease_separator else []
        for part in prerelease:
            if not _IDENTIFIER.fullmatch(part):
                return None
            # Purely numeric pre-release identifiers cannot have leading zeroes.
            if part.isdigit() and not _NUMBER.fullmatch(part):
                return None
        return cls(components + ["0"] * (3 - len(components)), prerelease)

    def compare(self, other: "SemanticVersion") -> int:
        """Compares this version with another parsed version.

        Returns a negative number if this version is smaller than other, zero if
        they are equal, or a positive number if this version is greater than other.
        Build metadata does not affect precedence: 1.0.0+build.1 and
        1.0.0+build.2 compare equally.
        """
        # Compare major, minor and patch numerically, in that order. The first difference wins:
        # 2.0.0 > 1.99.99, 1.10.0 > 1.9.99, and 1.2.4 > 1.2.3.
        # Parsed numeric components have no leading zeroes, so _compare_number can
        # compare them without integer conversion or its digit-count limits.
        for left, right in zip(self.components, other.components):
            result = _compare_number(left, right)
            if result:
                return result
        # With identical major/minor/patch components, a release without a pre-release
        # suffix has higher precedence than a pre-release: 1.0.0 > 1.0.0-beta.
        # Boolean comparison uses True > False; if neither has a suffix, both are True and equal.
        if not self.prerelease or not other.prerelease:
            return _compare(not self.prerelease, not other.prerelease)
        # Both versions have pre-release suffixes. Compare their dot-separated identifiers
        # from left to right, stopping at the first difference (e.g. "beta.2" => ["beta", "2"]).
        for left, right in zip(self.prerelease, other.prerelease):
            left_numeric, right_numeric = left.isdigit(), right.isdigit()
            # Two numeric identifiers compare numerically: beta.2 < beta.10.
            # A numeric identifier has lower precedence than a non-numeric one: 1 < alpha.
            # Two non-numeric identifiers compare by ordinal character order, case-sensitively:
            # alpha < beta and A < a. Parsing restricts identifiers to ASCII letters, digits and '-'.
            if left_numeric and right_numeric:
                result = _compare_number(left, right)
            elif left_numeric != right_numeric:
                result = -1 if left_numeric else 1
            else:
                result = _compare(left, right)
            if result:
                return result
        # All shared identifiers are equal. The longer suffix has higher precedence:
        # 1.0.0-alpha < 1.0.0-alpha.1. Equal lengths mean equal version precedence.
        return _compare(len(self.prerelease), len(other.prerelease))


def _compare(left, right) -> int:
    return (left > right) - (left < right)


def _compare_number(left: str, right: str) -> int:
    # Avoid integer conversion limits even for arbitrarily large components.
    return _compare((len(left), left), (len(right), right))


def match_semantic_version(op: str, user_value: object, rule_value: object) -> bool:
    """Checks whether the user's version matches a SemVer rule condition.

    Args:
        op: The SemVer operator.
        user_value: The version from the user's attribute.
        rule_value: A JSON array of version strings for IsOneOf/NotOneOf,
            or a single version for comparisons.

    Returns:
        True when the condition matches; False for invalid versions, invalid or
        empty lists, or unsupported operators.
    """
    user = SemanticVersion.parse(user_value)
    if user is None:
        return False
    if op in ("SemVerIsOneOf", "SemVerNotOneOf"):
        # Invalid or empty lists never match, even for NotOneOf.
        if not isinstance(rule_value, str):
            return False
        try:
            values = json.loads(rule_value)
        except (ValueError, RecursionError):
            return False
        if not isinstance(values, list) or not values:
            return False
        versions = [SemanticVersion.parse(value) for value in values]
        # Validate the entire list before matching, including negative membership.
        if any(version is None for version in versions):
            return False
        # Compare versions rather than raw strings: "4", "4.0.0", and "4.0.0+build.1"
        # are equal because missing components default to zero and build metadata is ignored.
        matches = any(user.compare(version) == 0 for version in versions)
        return matches if op == "SemVerIsOneOf" else not matches
    # <, <=, >, and >= compare against a single version.
    rule = SemanticVersion.parse(rule_value)
    if rule is None:
        return False
    # compare handles numeric components and pre-release identifiers. A negative result
    # means the user's version is smaller, zero means equal, and a positive result means greater.
    comparison = user.compare(rule)
    return {
        "SemVerLessThan": comparison < 0,
        "SemVerLessEqualThan": comparison <= 0,
        "SemVerBiggerThan": comparison > 0,
        "SemVerBiggerEqualThan": comparison >= 0,
    }.get(op, False)
