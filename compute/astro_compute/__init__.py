"""The compute service over the jyotisha engine.

TZ1 (29 Nov 2026): every zone comes from the pinned tzdata wheel (tzdata==2026.6, IANA 2026f, in
pyproject.toml and build/requirements-lambda.txt), never the host's table. The Lambda runtime's
table was 2026e, which put Cuba back on -05 on 1 Nov 2026, and AWS moves that runtime on its own;
the build host's table moves with its OS updates."""

import zoneinfo

zoneinfo.reset_tzpath(to=[])  # no search path, so zoneinfo reads every key from the tzdata package
zoneinfo.ZoneInfo.clear_cache()
