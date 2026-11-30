## Changes

- Add six semantic-version targeting operators for flag and segment rules, matching Evaluation Server behavior. Support abbreviated versions, SemVer prerelease precedence, and ignored build metadata. Invalid versions and invalid or empty lists never match, including negative membership. (#27)
- Fix segment condition dispatch when the server supplies `IsOneOf` or `NotOneOf` as the operator, while retaining support for legacy empty operators. (#27)

**Full Changelog**: https://github.com/featbit/featbit-python-sdk/compare/v1.2.2...v1.3.0
