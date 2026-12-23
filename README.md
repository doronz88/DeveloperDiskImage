[![Pypi version](https://img.shields.io/pypi/v/developer_disk_image.svg)](https://pypi.org/project/developer_disk_image/ "PyPi package")

# Overview

Store both types of Apple's DeveloperDiskImage files:

- `DeveloperDiskImage.dmg` & `DeveloperDiskImage.dmg.signature`
    - Used for each iOS version < 17.0
- The new Personalized images, but splitted to:
    - APFS
    - `BuildManifest.plist`
    - Trustcache
- The Cryptex1 assets, for installing the same DDI through `cryptexd` instead of the image mounter:
    - APFS
    - `BuildManifest.plist`
    - Trustcache
    - Cryptex info plist
    - Volume root hash

The split of the new format is requires for OS* other than macOS that will have trouble extracting the original APFS
image inside: `~/Library/Developer/DeveloperDiskImages`.

## Layout

| Directory | Consumed by |
|---|---|
| `DeveloperDiskImages/<version>/` | iOS < 17.0 |
| `PersonalizedImages/Xcode_iOS_DDI_Personalized/` | the image mounter (`mounter auto-mount` on iOS 17.0 - 17.3.1 without an RSD tunnel, and released pymobiledevice3 versions) |
| `PersonalizedImages/Xcode_iOS_DDI_Cryptex/` | `cryptexd` (`mounter auto-mount` from iOS 17.4 or over an RSD tunnel, and `cryptex auto-install`) |

The same two directories are published for tvOS, watchOS and visionOS, as `Xcode_tvOS_DDI_*`,
`Xcode_watchOS_DDI_*` and `Xcode_xrOS_DDI_*`. A device only accepts the image of its own platform: an
Apple TV refuses the iOS cryptex even though Apple signs it.

**Newer devices, such as the iPhone 18 series, can only use the Cryptex variant.** Every
`PersonalizedDMG` build identity is tied to an `ApChipID`/`ApBoardID` pair, so it only covers the
devices listed in the DDI's build manifest -- even Xcode 27.1's DDI stops at `iPhone18,5`. A device
outside that list has no identity to request a ticket for (pymobiledevice3 reports
`NoSuchBuildIdentityError`). The Cryptex1 identity names no device at all
(`Cryptex1,UseProductClass`, no chip or board), so the manifest doesn't limit which devices it can
be personalized for; Apple's signing server decides, as it does for Xcode.

This is why pymobiledevice3's `mounter auto-mount` installs the Cryptex variant through `cryptexd`
from iOS 17.4, setting up the RSD tunnel it needs by itself. The Personalized variant is kept for
backward compatibility: released pymobiledevice3 versions fetch exactly its paths, and iOS 17.0 -
17.3.1 without a tunnel still mounts it.

Every payload is published under a fixed file name, so download URLs stay predictable across
releases:

| File | Personalized | Cryptex |
|---|---|---|
| `BuildManifest.plist` | yes | yes |
| `Image.dmg` | `PersonalizedDMG` | `Cryptex1,GenericDmg` |
| `Image.dmg.trustcache` | `LoadableTrustCache` | `Cryptex1,GenericTrustCache` |
| `Image.dmg.cryptex_info` | -- | `Cryptex1,CryptexInfoPlist` |
| `Image.dmg.root_hash` | -- | `Cryptex1,GenericVolume` |

Those paths on `main` always hold the newest published build. Each published build also stays
available at an immutable tag named after the iOS DDI's `ProductBuildVersion`, `ddi-<build>`, for
example
`https://raw.githubusercontent.com/doronz88/DeveloperDiskImage/ddi-27C47/PersonalizedImages/Xcode_iOS_DDI_Cryptex/Image.dmg`.
pymobiledevice3 reads the tag of the build it was released for, so updating `main` does not change
what a released version downloads (releases from before the tags existed read `main`). CI creates the tag when a new build is merged
(`git tag -l 'ddi-*'` lists them); the builds published before that were tagged by hand:

| Tag | Commit | Cryptex variant |
|---|---|---|
| `ddi-27C47` | `03e4af7` | yes |
| `ddi-27B52` | `a9ae4c1` | yes |
| `ddi-27A5228h` | `e2aaeac` | yes |
| `ddi-27A5194q` | `b122caa` | no |
| `ddi-17E5179g` | `4be0135` | no |
| `ddi-17B5045g` | `4c78fd4` | no |
| `ddi-17A324` | `697baed` | no |
| `ddi-16E5121h` | `7de5fc3` | no |
| `ddi-16B40` | `a47eb03` | no |
| `ddi-16A242d` | `e802dda` | no |
| `ddi-15F31c` | `2cfca05` | no |
| `ddi-15A240d` | `f705492` | no |
| `ddi-15A5160n` | `098ef29` | no |

Every tag holds the Personalized variant under the fixed names above. Up to `ddi-27A5194q` its
`BuildManifest.plist` still declares Apple's own paths, and the Cryptex variant was not published
yet.

Apple's own paths embed a build number (`022-22107-072.dmg`), so the published
`BuildManifest.plist` is rewritten to declare the fixed names instead. Only `Info.Path` is
adjusted -- the digests personalization depends on are untouched -- which keeps a downloaded
cryptex directory usable as a drop-in `Restore` directory.

## Updating

`update_ddi.py` refreshes every variant from a local Xcode installation. macOS only, no
dependencies, run it with [uv](https://docs.astral.sh/uv/):

```shell
uv run --script update_ddi.py             # refresh every variant of every platform's DDI
uv run --script update_ddi.py --dry-run   # report what would change, write nothing
uv run --script update_ddi.py --platform tvOS --variant cryptex
```

Pass `--script` so uv runs it as a standalone script rather than treating this repository as a uv
project (which would leave a stray `uv.lock` and `.venv` behind).

It reads Xcode's bundle from `/Library/Developer` (falling back to attaching
`CoreDevice/CandidateDDIs/<platform>_DDI.dmg` when no expanded copy exists), verifies every payload
against the SHA-384 digests in the build manifest before publishing it, and removes stale files
left over from a previous build. Once the update is merged and tagged, bump `LATEST_DDI_BUILD_ID`
in pymobiledevice3 to the build it reports.

# Python package

Additionally, this repo provides a python API for accessing this repository.
You can install it as follows:

```shell
python3 -m pip install -U developer_disk_image
```

## Example usage

Payloads are fetched from `raw.githubusercontent.com`, which is not subject to the REST API's
60-requests-per-hour anonymous quota, so no GitHub token is needed. `create()` accepts a `ref`
(branch, tag or commit) to read a revision other than `main`, e.g. `ref='ddi-27C47'` for one
specific build.

```python
from developer_disk_image.repo import DeveloperDiskImageRepository

repo = DeveloperDiskImageRepository.create()

# will get both the APFS and the signature file
developer_disk_image = repo.get_developer_disk_image('16.4')

# will get all necessary files for mount
personalized_disk_image = repo.get_personalized_disk_image()

# will get all necessary files for installing the DDI as a cryptex
cryptex_disk_image = repo.get_cryptex_disk_image()
```

Writing the cryptex assets back out under their published names produces a directory that
`cryptexd` clients accept as-is:

```python
from pathlib import Path

from developer_disk_image.repo import CRYPTEX_IMAGE_PAYLOADS

restore = Path('Xcode_iOS_DDI_Cryptex')
restore.mkdir(parents=True, exist_ok=True)
for field, name in CRYPTEX_IMAGE_PAYLOADS.items():
    (restore / name).write_bytes(getattr(cryptex_disk_image, field))
```

# License

The Python package and the scripts in this repository are released under the
[MIT License](LICENSE).

That license covers only this repository's own code. It does not cover, and grants no rights
in, the disk images and their accompanying files under `DeveloperDiskImages/` and
`PersonalizedImages/`: those are Apple's, see the legal notice below. They are not part of the
Python package, which only downloads them on request.

# Legal notice

This repository is not affiliated with or endorsed by Apple Inc. Apple, iOS and Xcode are
trademarks of Apple Inc.

The disk images and their accompanying files are Apple's property, as shipped with Xcode.
They are mirrored here solely for interoperability, mainly for Linux and Windows, where Xcode is
not available: so developers there can use the developer services of their own devices.

- The files are unmodified, except for the `Info.Path` key of the published
  `BuildManifest.plist`, rewritten to match this repository's fixed file names.
- Nothing here bypasses Apple's protections: on iOS 17 and later, every image still requires a
  per-device signature issued by Apple's signing server before a device will mount it.
- No fee is charged and nothing here is sold.

**Rights holders:** to request removal, please open an issue or contact the
[maintainer](https://github.com/doronz88). Valid requests will be honored promptly.
