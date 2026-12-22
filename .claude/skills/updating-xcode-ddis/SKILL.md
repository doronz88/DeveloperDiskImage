---
name: updating-xcode-ddis
description: Use when asked to "update ddis" / refresh the DeveloperDiskImage repository (doronz88/DeveloperDiskImage) from a newly installed Xcode, to bump or pin `LATEST_DDI_BUILD_ID` in pymobiledevice3, when pymobiledevice3 warns "Downloaded personalized image has unexpected ProductBuildVersion", or when asked whether a new Xcode DDI adds supported device models.
---

# Updating Xcode DDIs

Two repos move together: this one publishes the payloads and tags each build `ddi-<build>`, pymobiledevice3 (checkout assumed at `~/dev/pymobiledevice3`) pins the build id it expects and downloads from that tag. **Report the model-list diff to the user before creating a branch or writing anything** — it decides whether the update ships.

## Steps

1. **Sync, read-only.** `git fetch --prune origin` in both repos. Local `main` may be months stale; every baseline below is `origin/main`.
2. **Model-list diff (required):**
   `python3 .claude/skills/updating-xcode-ddis/ddi_model_diff.py` (from this repo's root)
   First line shows `<published build> -> <Xcode build>`. Same build → nothing to do, say so and stop.
3. **Prior attempts:** `gh pr list --state all --search '<build>'` in both repos.
4. **Tell the user**, verbatim from the diff output: old → new build, added/removed `SupportedProductTypes`, added/removed boards — also when it is all "none" — plus any prior PR for this build and how it ended.
   If no model was added, or a prior PR for this build was closed unmerged, ask whether to proceed and stop until answered. A no-new-models update has been declined before (PRs opened, then closed).
   The model list is not the only reason to update: the DDI carries the developer daemons (`dtdeviceinfod`, `dtremotedisplayd`, ...), so a newer one can change what the CoreDevice services reply. If the update is wanted for such a change, say so when asking, name the daemon and the observed difference between the two builds, and put that reason in both PR bodies. Example: 27A5228h's `dtdeviceinfod` reports neither `active` nor `backlightState` per display, 27B52's reports both, which pymobiledevice3 needs to pick a foldable's lit panel.
5. **Branch from `origin/main`:** `git checkout -b bugfix/image-<build> origin/main --no-track`. Name taken by an earlier attempt → `git log origin/main..<branch>` to see what it holds, tell the user, and let them pick reuse or delete; do not `-B`/`-D` it silently.
6. **Refresh payloads with the repo's script — never copy files by hand:**
   `uv run --script update_ddi.py` from the repo root (`--dry-run` to preview). It publishes both `Personalized` and `Cryptex` variants of iOS, tvOS, watchOS and visionOS (`xrOS`), verifies SHA-384 digests, and rewrites `Info.Path` to the fixed `Image.dmg*` names. Expect 32 changed files; "Wrote 0" means the branch already held this build.
7. **DDI PR:** `git add PersonalizedImages`; `git commit -m 'maintenance: Update DDIs to `<build>`'` (single quotes — the title contains backticks); push; `gh pr create --base main`.
8. **Merge the DDI PR, then check its tag:** merging runs the `Tag DDI build` workflow, which creates `ddi-<build>` at the merge commit. Confirm with `git ls-remote --tags origin 'ddi-<build>'` before going on. An existing tag is never moved or deleted: released pymobiledevice3 versions download from it.
9. **Pin PR in pymobiledevice3**, only once the tag exists: this pymobiledevice3 downloads from `ddi-<build>`, so without the tag it has nothing to fetch. Branch `feature/latest-ddi-<build>` from `origin/master`; set `LATEST_DDI_BUILD_ID` in `pymobiledevice3/services/mobile_image_mounter.py`; `uv run --no-sync pytest -m "not device" tests/services/test_cryptexd.py tests/test_tss_cryptex1.py` (bare `pytest`/`python3 -m pytest` lack the deps); `git add pymobiledevice3/services/mobile_image_mounter.py` only — the tree carries unrelated untracked files; commit/title `mobile_image_mounter: Bump version to `<build>``; `--base master`; body names the DDI PR and the tag. When the pin merges no longer matters to users: every pymobiledevice3 release reads its own build's tag, so updating `main` here changes nothing for them.
10. **Declined or closed:** `gh pr close` both, delete the remote branches, check out `main`/`master`, and list the leftover local branches for the user.

## Common mistakes

| Mistake | Consequence |
|---|---|
| Working on local `main` without fetching | Misses `update_ddi.py` / newer DDIs; diff computed against the wrong baseline |
| Copying `*.dmg` by hand | Manifest paths still point at `022-xxxxx-xxx.dmg`; Cryptex variant not updated |
| Branching or opening PRs before the model diff | User learns afterwards that nothing changed; PRs closed, stray branches left behind |
| Alarm at `sha384 ok, 122/140 identities` | Expected: the other identities declare a shorter, non-SHA-384 digest of the same file |
| `git add -A` | Sweeps unrelated untracked files into the PR |
| Bumping the pin before `ddi-<build>` exists | That pymobiledevice3 cannot download its DDI at all |
| Moving or deleting a `ddi-*` tag | Changes or breaks what released pymobiledevice3 versions download |
| Treating "no models added" as "nothing changed" | Misses behaviour changes in the DDI's daemons; a device can answer differently on the same iOS build depending on the mounted DDI (check with `pymobiledevice3 mounter list`) |

`ddi_model_diff.py` reads the full Xcode manifest (Personalized and Cryptex identities both live in it). `--ref <git-ref>` compares against an older baseline; `--platform tvOS|watchOS|xrOS` for the other published DDIs.
