"""Reject publication when the version already exists on GitHub or PyPI."""

import os
import sys
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


def check_release_version(version):
    tag = quote("v" + version, safe="")
    repo = os.environ["GITHUB_REPOSITORY"]
    endpoints = [
        (f"https://api.github.com/repos/{repo}/git/ref/tags/{tag}", True),
        (f"https://api.github.com/repos/{repo}/releases/tags/{tag}", True),
        (f"https://pypi.org/pypi/fb-python-sdk/{quote(version, safe='')}/json", False),
    ]
    for url, github in endpoints:
        headers = {"User-Agent": "featbit-release-check"}
        if github:
            headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
        try:
            with urlopen(Request(url, headers=headers), timeout=30):
                pass
        except HTTPError as error:
            if error.code == 404:
                continue
            raise
        raise SystemExit(f"Version already exists: {url}")
    print(f"Version {version} is available for publication.")


if __name__ == "__main__":
    check_release_version(sys.argv[1])
