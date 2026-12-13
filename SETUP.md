# Releasing SNS Player

Use English for interface text, documentation, commits and release notes.

1. Start a feature branch from the latest main branch. Install the build dependencies in README.md.
2. Build and exercise a package locally with the commands in README.md. Use a disposable desktop session for interactive playback tests.
3. Open a pull request. The workflow builds optimized C++ executables on Ubuntu 24.04 for AMD64 and ARM64, tests playback offscreen and through Mesa OpenGL, and builds the compatibility package. Check each job before merging.
4. A change to the player, package, build script or workflow on main runs the checks again. Only the final publish job can write a release. It uploads the native packages, the migration package and SHA256SUMS. Check the latest release and its assets before announcing it.

The version is 2.0 followed by the workflow run number. For a local build override SNS_VERSION with a three-part numeric version. To reproduce the migration package, put the two tested native installers of the same version in dist/ and run `SNS_BUNDLE=1 sh build.sh` with the matching SNS_VERSION.

The 1.x updater pins the all.deb filename and checks the Architecture field. The migration bundle contains both native executables and a small architecture selector. The 1.x Python player remains available in this bundle for other processor types. A native installation uses the executable matching the local architecture for subsequent updates. Keep the migration package available for users upgrading from older versions.

Do not commit local media, settings, credentials, test output or installer binaries to the source tree.
