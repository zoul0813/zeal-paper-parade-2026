"""Record checksums of the exact gif2zeal bytes expected on the TF card."""
from pathlib import Path
import sys

output, *inputs = map(Path, sys.argv[1:])
checks = []
for asset in inputs:
    digest = 0
    for byte in asset.read_bytes():
        digest = (digest * 31 + byte) & 0xffff
    checks.append(str(digest))
output.write_text(
    f"#define PALETTE_CHECK {checks[0]}u\n#define SPRITES_CHECK {checks[1]}u\n"
    + "static const uint16_t scene_checks[][2] = {\n"
    + "".join(f"    {{{a}u, {b}u}},\n" for a, b in zip(checks[2::2], checks[3::2]))
    + "};\n"
)
