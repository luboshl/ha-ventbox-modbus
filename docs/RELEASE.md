# Releasing Ventbox Modbus

## Publish a version

1. Choose the integration version. Increment the patch number for compatible fixes, the minor number for compatible features, or the major number for breaking changes. Set `version` in [manifest.json](../custom_components/ventbox_modbus/manifest.json) to that number.
2. Update both READMEs for user-visible changes. If the release requires a newer Home Assistant, also update the minimum version in [hacs.json](../hacs.json) and the [test matrix](../.github/workflows/validate.yml).
3. Merge the changes and verify that the **Validate** workflow passed on the exact commit to release. Check every Home Assistant test job, hassfest and the HACS action with all checks enabled.
4. Publish a full GitHub release targeting that commit. Use the manifest version prefixed with `v` as the tag (for example, `1.0.0` becomes `v1.0.0`). Describe changes users will notice and any steps they need to take when upgrading. The Marketplace and HACS can install the integration from GitHub's source archive.
5. In a test instance, install the published version using the link in the README. Add a unit, reload the integration and verify the serial number and measurements. Test installation through HACS while older Home Assistant versions using HACS are supported. When a previous release exists, also upgrade an existing installation and verify that its configuration and entity IDs are preserved, or follow and verify any documented migration.

## Submit to the catalog once

Users can install the integration from the README link before catalog inclusion. To make it searchable by name, the repository owner or a major contributor can submit it after publishing a release that passed validation.

Create a branch from `master` in a personal fork of [hacs/default](https://github.com/hacs/default). Add `luboshl/ha-ventbox-modbus` in alphabetical order to the root `integration` file, open a pull request, allow maintainer edits and complete the PR template. After the PR is merged and the catalog refreshes, the listing tracks subsequent releases from the same repository.

See the [integration publishing guide](https://contributors.home-assistant.io/marketplace/guides/integrations/) and [catalog submission requirements](https://contributors.home-assistant.io/marketplace/guides/catalog/).
