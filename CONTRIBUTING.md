# Contributing

Thanks for helping improve the CITYSPORTS integration. Please open an issue before
making substantial changes. Contributions must preserve the read-only default and individually opt-in, state-gated controls.

## Tests

Use Python 3.14 for the pinned upstream library and target Home Assistant version.
Run `python -m unittest discover -s tests -v` and
`python -m compileall -q custom_components` from the repository root.
The dependency-free probe and telemetry tests can also run on Python 3.11.
GitHub Actions runs tests and Home Assistant Marketplace validation.
See [Development and hardware checks](docs/development.md) for the acceptance
checklist, Windows Bluetooth probe and protocol references.

## Hardware reports

Include the treadmill model, Home Assistant version, Bluetooth adapter/proxy
type, expected versus actual sensor state and relevant debug logs. Remove
Bluetooth addresses, hardware identifiers and private workout information.
Do not submit raw device-info packets. Keep testing under physical supervision;
never add automatic belt motion commands or weaken the control state and speed checks. The opt-in normal Stop command is not an emergency stop.

## Releases

Open a pull request against `main` with a Conventional Commit title:

- `feat: add a sensor` for a minor release.
- `fix: correct a sensor reading` or `perf: reduce polling overhead` for a patch release.
- `feat!: change the entity contract` for a breaking (major) release.
- `docs: update installation instructions`, `test:`, `ci:` and `chore:` for changes that do not require a release.

Use **Squash and merge** with the PR title as the commit subject. After tests and
Marketplace checks pass on `main`, Python Semantic Release updates the
integration manifest, changelog, Git tag and GitHub release automatically.
Do not manually increment the manifest version or create release tags.

Follow the [maintainer publishing checklist](docs/publishing.md).
