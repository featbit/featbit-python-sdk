# Publishing

Pull requests run CI automatically. Merging to `master` does not publish a package.

1. Update the version in `pyproject.toml`, refresh `uv.lock` with `uv lock`,
   and replace `release/description.md` with notes for that version only.
   Compare against the previous release tag and document compatibility changes.
2. Review the changes, confirm PR CI passes, and merge to `master`.
3. In GitHub Actions, select **Upload Python Package**, choose **Run workflow**,
   and select `master`. Runs from other branches or tags skip publication.
4. Approve the `py-production` environment after checking the selected commit,
   version, and release notes.
5. Verify the workflow succeeds and the version appears on GitHub Releases and PyPI.

The workflow serializes releases and rejects existing Git tags, GitHub releases,
or PyPI versions. Lookup errors other than HTTP 404 stop the run. The workflow
builds and verifies distributions before approval and checks the version after
approval, before creating a release tag at the selected commit and publishing to PyPI.

If a run partially publishes, inspect both destinations before deciding how to
recover. The existing-version check blocks reruns for a version that already exists.
