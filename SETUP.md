# Publishing SNS Player

This guide is for maintainers of [Vinay-Singh-sns/SNS-player](https://github.com/Vinay-Singh-sns/SNS-player). Users only need the Ubuntu installer. Installing the app or extracting the archive does not change GitHub.

Write all repository documentation, comments, commit messages, release notes and interface text in English.

## Publish from the release archive

1. Extract the ZIP to a fresh directory. Open a terminal there. Install Git and the GitHub CLI and sign in with an account that can update the repository and its workflow.

   ```bash
   sudo apt update
   sudo apt install git gh
   gh auth login --hostname github.com --web --git-protocol https --scopes workflow
   ```

2. Run the included helper as your regular user.

   ```bash
   bash enable-updates.sh
   ```

3. The helper clones the public repository into `github-source/`. It can populate a new repository or upgrade unchanged 1.1.0 or 1.2.0 files, including README.md and SETUP.md. It compares each existing file with the new file and the recorded checksums of previous releases. If a file contains other edits, the helper stops before copying the release. Review and merge those edits manually in the clone.
4. Review the staged file list. From a second terminal in the extracted directory you can run `git -C github-source diff --cached` to inspect each change. Press **Enter** to cancel or type **PUBLISH** to commit the files and push to the default branch. The helper excludes local installers, archives, videos, settings and credentials. It leaves the repository’s visibility unchanged.
5. Check [Actions](https://github.com/Vinay-Singh-sns/SNS-player/actions) for **SNS Player release**. After a successful build and test run, check [Releases](https://github.com/Vinay-Singh-sns/SNS-player/releases) for the installer and SHA256SUMS. The updater checks public stable releases only.

A cancelled run leaves the staged checkout in place for review. Work in that checkout or extract a fresh copy before running the helper again.

## Use an existing checkout

Create a branch and merge the files from `app/`, `data/`, `tests/`, `build.sh`, `README.md`, `SETUP.md`, `LICENSE` and `.github/workflows/release.yml` into the repository root. Use **Ctrl+H** to see the hidden workflow directory in Files. Preserve unrelated edits and check the diff before committing.

```bash
git switch -c player-1.3
# Merge the release files into this checkout before building.
sh build.sh
/usr/bin/python3 tests/test_player.py
/usr/bin/python3 tests/test_update.py
git add app data tests build.sh README.md SETUP.md LICENSE .github/workflows/release.yml
git diff --cached --stat
git diff --cached
git commit -m "Install verified online updates directly from the player"
git push -u origin player-1.3
```

Open a pull request and merge the reviewed changes into the default branch. The workflow runs for changes to the app, packaging data, build script or workflow. For a manual run, choose **Actions → SNS Player release → Run workflow** on the default branch.

## Release numbering and verification

The local build uses the version in `data/control`. GitHub Actions uses `1.3.<run number>`. The complete version is written to the installed app, package metadata, installer name and release tag. The workflow builds on Ubuntu 24.04 and tests the packaged app before publishing. GitHub Actions must have permission to create releases.

For a manual build, choose a version above the latest published release. For example, if the latest version is 1.3.6, build 1.3.7 with the following commands.

```bash
SNS_VERSION=1.3.7 sh build.sh
(cd dist && sha256sum -c SHA256SUMS)
dpkg-deb --field dist/sns-player_1.3.7_all.deb Package Version Architecture
```

Publish both `dist/sns-player_1.3.7_all.deb` and `dist/SHA256SUMS` on the stable tag `v1.3.7`. Keep future automated version numbers higher than any manual release. In the installed player, **⋯ → Update SNS Player** checks for a newer release and starts installation after verification. Ubuntu may request administrator approval. Clients on the 1.1 and 1.2 series also ask for **Install and restart** on their first upgrade.

## Troubleshooting

- If GitHub rejects a workflow change, review account access and run `gh auth refresh -h github.com -s workflow` when the workflow scope is missing.
- If the player cannot find a release, check the repository visibility, release status, version and filenames. The repository path in `app/updater.py` must match the publishing repository.
- If verification fails, check the uploaded checksum against the installer produced by the same build. Do not install a package with a mismatched checksum.
- To upgrade offline, choose **Open .deb** in the update dialog and select a newer trusted installer. Ubuntu handles administrator authorization.
