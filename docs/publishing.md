# Publishing to Home Assistant Marketplace

The Marketplace is built into Home Assistant starting in 2026.11. It uses
the HACS catalog and `hacs.json` metadata. This integration targets 2026.12.0
or newer due to its Python dependency.

## Repository setup

- Public repository: `djamelinfo/citysports-ha`.
- Description: Local Bluetooth monitoring for CITYSPORTS EFC treadmills in Home Assistant.
- Topics: `home-assistant`, `hacs`, `home-assistant-integration`, `bluetooth`,
  `esphome`, `citysports`, `treadmill`.
- Enable GitHub Issues and Actions.
- Enable squash merging and configure the default squash commit message to use
  the pull request title. Require the tests, HACS, hassfest and PR title checks
  before merging.
- The release workflow needs write access to contents through the built-in
  `GITHUB_TOKEN`. If a protected branch blocks the release bot from committing
  the version change, configure a narrowly scoped release GitHub App/bypass
  policy; do not disable protections broadly or store a personal token in code.

## Automated semantic releases

The `Semantic release` workflow runs when changes reach `main` (normally by
squash-merging a PR). It first runs the test and validation workflows on the
merged commit. Only after both pass does it run Python Semantic Release.
It serializes release jobs and skips stale commits if main has advanced.

| PR title example | Release |
|---|---|
| `feat: add workout sensor` | Minor, e.g. 0.1.0 to 0.2.0 |
| `fix: correct speed calculation` | Patch, e.g. 0.1.0 to 0.1.1 |
| `feat!: change entity contract` | Major, e.g. 0.1.0 to 1.0.0 |
| `docs: improve installation guide` | No version change |

With no existing SemVer tags, the initial feature merge produces `0.1.0`.
Semantic Release updates `custom_components/citysports/manifest.json` and
`CHANGELOG.md`, commits them to main, tags that commit, and creates a full
GitHub release with generated release notes. The standard GitHub source
archive contains the component; no PyPI publishing or special ZIP is needed.
Manual reruns are available under Actions > Semantic release > Run workflow
on main. Do not manually edit versions or create tags during normal releases.

## First release

1. Make sure a public repository and base branch `main` exist on GitHub.
2. Push a feature branch and open a PR titled
   `feat: prepare CITYSPORTS integration for Marketplace`.
3. Verify unit/compatibility, HACS, hassfest and title checks pass on the PR.
   Do not ignore HACS validation checks.
4. Perform the [hardware checklist](development.md#hardware-acceptance-checklist) with a WP9 and an
   active Bluetooth proxy/local adapter, using manual installation of the
   feature branch before merging. Resolve failures before claiming support.
5. Squash and merge using the PR title as the commit subject. Verify the
   automated release succeeds and tag `0.1.0` matches the manifest.
   A Git tag alone does not qualify for catalog submission.
6. Test installation through Settings > Marketplace > Custom repositories,
   using `https://github.com/djamelinfo/citysports-ha` as an integration.
   The standard source archive contains `custom_components/citysports`;
   no special release ZIP is needed for Marketplace installation.

## Default catalog submission

After the above checks pass and a full release exists:

1. Fork [hacs/default](https://github.com/hacs/default), create a branch from
   its `master`, and add `djamelinfo/citysports-ha` to the `integration` list
   in alphabetical order.
2. Open a pull request from the repository owner's account, using the official
   template. Include the release link, passing HACS and hassfest workflow links,
   and only truthful checklist statements.
3. Wait for review. Until accepted, users can add the custom repository directly.

Official references:

- [Publish a custom integration](https://contributors.home-assistant.io/marketplace/guides/integrations/)
- [Catalog submission](https://contributors.home-assistant.io/marketplace/guides/catalog/)
- [Validation checks](https://contributors.home-assistant.io/marketplace/reference/validation/)
