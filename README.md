# eternego-mac-build

A borrowed Mac for Eternego's releases. Eternego lives on its own forge, git.eternego.ai; this repo
holds only the workflow that builds, signs, notarizes and smoke-tests the macOS dmg on a
GitHub-hosted Mac, from the tagged source on the forge. It is deleted after each release.

The workflow, `.github/workflows/mac.yml`, is eternego's `ci/mac-workflow.yml`, pushed here by
eternego's `ci/build-mac.sh`: <https://git.eternego.ai/repos/eternego-ai/eternego/master/ci/mac-workflow.yml>
