#!/usr/bin/env bash
# Shared by the independent binary and Docker jobs; source from the repo root.
resolve_release_metadata() {
  VERSION="${INPUT_VERSION:-${GITHUB_REF#refs/tags/v}}"
  # Keep metadata and image tags safe, including manual input.
  if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?$ ]]; then
    echo "Invalid release version: $VERSION" >&2
    return 1
  fi
  DRIVER_ID="$(jq -er '.driver_id | select(type == "string" and length > 0)' driver.json)"
  IS_PRERELEASE=false
  if [[ "${VERSION%%+*}" == *-* ]]; then
    IS_PRERELEASE=true
  fi
  {
    echo "VERSION=$VERSION"
    echo "DRIVER_ID=$DRIVER_ID"
    echo "IS_PRERELEASE=$IS_PRERELEASE"
  } | tee -a "$GITHUB_ENV" "$GITHUB_OUTPUT"
}
