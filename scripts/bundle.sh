#!/usr/bin/env bash
#
# Bundle the Pattern Library for the Polar digital-product downloads.
#
# Produces per-tier zips in dist/:
#   - pattern-library-learn-<VERSION>.zip  (Junior tier — $39)
#   - pattern-library-pro-<VERSION>.zip    (Senior tier — $79)
#   - pattern-library-team-<VERSION>.zip   (Team tier   — $99)
#   - pattern-library-<VERSION>.zip        (backup — everything)
#
# Usage:
#     ./scripts/bundle.sh                            # all tiers, v1.0.0
#     ./scripts/bundle.sh 2.0.0                      # all tiers, v2.0.0
#     ./scripts/bundle.sh 2.0.0 --tier pro           # only Pro
#     ./scripts/bundle.sh 2.0.0 --tier learn         # only Learn
#     ./scripts/bundle.sh 2.0.0 --tier team          # only Team
#     ./scripts/bundle.sh 2.0.0 --tier all           # explicitly all
#
# Tier contents:
#   learn: patterns-learn/  + shared/ + README + LICENSE
#   pro:   patterns-pro/    + shared/ + README + LICENSE + docs/
#   team:  patterns-pro/    + team-toolkit/ + shared/ + README + LICENSE + docs/
#   all:   everything above bundled together (backup archive)
#
# Excludes: __pycache__, .pytest_cache, .venv, .DS_Store, .env*,
# .git, node_modules — anything that could accidentally leak local
# state or bloat the archive.
#
# Requires: bash, zip, tar, find. Runs on macOS + Linux + CI.

set -euo pipefail

VERSION="${1:-1.0.0}"
TIER="all"

# Parse --tier flag (accepts --tier=pro or --tier pro)
shift || true
while [ "$#" -gt 0 ]; do
    case "$1" in
        --tier=*)
            TIER="${1#--tier=}"
            shift
            ;;
        --tier)
            TIER="${2:-all}"
            shift 2
            ;;
        *)
            echo "warning: unknown arg '$1' — ignoring" >&2
            shift
            ;;
    esac
done

case "$TIER" in
    learn|pro|team|all) ;;
    *)
        echo "error: --tier must be one of: learn, pro, team, all (got '$TIER')" >&2
        exit 1
        ;;
esac

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="${ROOT}/dist"

if ! command -v zip >/dev/null 2>&1; then
    echo "error: zip is required but not installed" >&2
    exit 1
fi

# Common tar excludes reused by every tier.
TAR_EXCLUDES=(
    --exclude='__pycache__'
    --exclude='.pytest_cache'
    --exclude='.venv'
    --exclude='.DS_Store'
    --exclude='.env'
    --exclude='.env.*'
    --exclude='.git'
    --exclude='node_modules'
    --exclude='dist'
    --exclude='.github'
    --exclude='scripts'
    --exclude='todos.md'
    --exclude='landing'
)

# Reset dist dir on the first bundle run of the session.
if [ ! -d "${DIST}" ]; then
    mkdir -p "${DIST}"
fi

# Bundle a single tier. Args:
#   $1 = tier name (learn|pro|team|all)
#   $2..$N = source directories/files relative to ROOT to include
bundle_tier() {
    local tier_name="$1"
    shift
    local sources=("$@")

    local staging="${DIST}/pattern-library-${tier_name}-${VERSION}"
    local archive="${DIST}/pattern-library-${tier_name}-${VERSION}.zip"

    # For the "all" backup archive, drop the tier name so it matches
    # v1.0's original filename shape.
    if [ "$tier_name" = "all" ]; then
        staging="${DIST}/pattern-library-${VERSION}"
        archive="${DIST}/pattern-library-${VERSION}.zip"
    fi

    rm -rf "${staging}" "${archive}"
    mkdir -p "${staging}"

    # Copy sources through a tar pipe so excludes take effect.
    tar -cf - "${TAR_EXCLUDES[@]}" -C "${ROOT}" "${sources[@]}" \
        | tar -xf - -C "${staging}"

    # Stamp version + tier into the archive itself.
    cat > "${staging}/VERSION" <<EOF
Acilox Pattern Library
Tier:    ${tier_name}
Version: ${VERSION}
Built:   $(date -u +"%Y-%m-%dT%H:%M:%SZ")

See README.md for the catalog and LICENSE for the terms of use.
EOF

    # Sanity checks.
    for required in README.md LICENSE; do
        if [ ! -f "${staging}/${required}" ]; then
            echo "error: ${required} missing from ${tier_name} staging" >&2
            exit 1
        fi
    done

    # Create the zip (reproducible: -X strips macOS extended attrs).
    (cd "${DIST}" && zip -qrX "$(basename "${archive}")" "$(basename "${staging}")")

    # Clean up staging.
    rm -rf "${staging}"

    local size
    size=$(du -h "${archive}" | cut -f1)
    local sha256
    sha256=$(shasum -a 256 "${archive}" | awk '{print $1}')
    echo "  ${tier_name}: ${archive} (${size}, sha256=${sha256:0:12}...)"
}

echo "Building Pattern Library v${VERSION} — tier=${TIER}"
echo ""

# Sources per tier (relative to ROOT).
# `patterns-learn/`, `team-toolkit/`, `shared/` may be empty during
# early Phase 0 — tar handles empty dirs fine, they just result in
# an empty folder in the archive.

case "$TIER" in
    learn)
        bundle_tier "learn" README.md LICENSE patterns-learn shared
        ;;
    pro)
        bundle_tier "pro" README.md LICENSE patterns-pro shared docs
        ;;
    team)
        bundle_tier "team" README.md LICENSE patterns-pro team-toolkit shared docs
        ;;
    all)
        bundle_tier "learn" README.md LICENSE patterns-learn shared
        bundle_tier "pro"   README.md LICENSE patterns-pro shared docs
        bundle_tier "team"  README.md LICENSE patterns-pro team-toolkit shared docs
        bundle_tier "all"   README.md LICENSE patterns-pro patterns-learn team-toolkit shared docs
        ;;
esac

echo ""
echo "Done. Upload the appropriate tier zip to Polar as the digital-product download."
