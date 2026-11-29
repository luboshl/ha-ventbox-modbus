# Publishing 0.1.0

1. Review the register coverage and the hardware verification notes. Merge the reviewed PR separately. Confirm the version in the manifest is `0.1.0`.
2. Check the Validate workflow on the intended main commit (both Core images, hassfest and HACS). Inspect any first-release prerequisite explicitly. Keep the repository description, topics and issue tracker enabled.
3. After separate release approval, create a GitHub release targeting that exact commit, with a new tag `v0.1.0`. Include installation instructions and the known TCP control limitations in the notes. Publish a full release. The standard repository layout uses GitHub's source archive.
4. Install the released repository in an isolated Marketplace instance and an older HACS instance, add a unit, reload it and verify the serial and measurements. Run Validate again to include checks that inspect the published release.
5. Catalog submission is a separate maintainer decision. It requires a published release and clean action runs without ignored checks.

See [custom integrations](https://contributors.home-assistant.io/marketplace/guides/integrations/) and [catalog submission](https://contributors.home-assistant.io/marketplace/guides/catalog/).
