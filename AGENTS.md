# Repository guidance

This repository contains a public Home Assistant integration for Ventbox Modbus devices.

## Documentation

- Keep `README.md` current whenever the integration's installation, configuration, supported devices, features, or user-visible behavior changes.
- Maintain `README.md` in Czech. It may include a short English introduction for international visitors; offer an English localization if there is interest.
- Write source code, code comments, and repository/agent instructions in English.
- Put project documentation and technical/implementation notes in `docs/`. Keep the repository root for entry-point files such as `README.md`, `LICENSE`, and project metadata.
- Clearly distinguish verified device behavior from assumptions, and preserve source references for protocol details.
- Only add information suitable for publication in this public repository. Do not include private network addresses, credentials, personal details, or household-specific operating procedures.

## Source material

- `docs/MODBUS_V3_2025.xlsx` is the supplied Modbus register reference.
- `docs/MODBUS_V3_2025.md` is its agent-readable transcription. When updating the transcription, preserve register addresses, register types, data types, units, scaling, and source caveats. Mark unclear or blank source fields as unspecified instead of inferring values.
