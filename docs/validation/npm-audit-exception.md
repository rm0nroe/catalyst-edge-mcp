# Retired npm audit exception (historical record)

**Retired 2026-12-18. No audit exceptions are active.**

The December 17 installed-artifact job (run 50122460641, job 154548816470)
reported eight affected packages (one critical, seven high). The previous
exception expired and could not cover the additional findings. The following
locked dependency remediation replaces, rather than extends, the exception:

| Dependency | Previous | Remediated |
| --- | --- | --- |
| node-forge | 1.4.0 | 1.4.5 |
| undici | 6.29.0 | 6.29.2 |
| cross-spawn | 7.0.6 | 7.1.2 |
| zod | 3.25.76 and 4.1.11 | 4.6.7 (one copy) |
| @vercel/oidc | 3.8.2 | 4.0.6 |
| @vercel/cli-config | 0.2.2 | 0.3.6 |

The patched versions are published on npm. The minimum fixes for the December
findings include [Forge 1.4.4](https://github.com/advisories/GHSA-w73w-hhm4-q25p),
[Undici 6.29.1](https://github.com/nodejs/undici/releases/tag/v6.29.1),
[Cross-spawn 7.1.1](https://github.com/advisories/GHSA-w3gc-668g-rf8f), and
[Zod 4.6.6](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5).
MCPB 2.1.2 is still the latest published `@anthropic-ai/mcpb` and declares Zod 3.
Blob 2.6.1 and the newer 2.9.0 release both declare OIDC 3. The exact
overrides intentionally cross those two dependency ranges; remove them when
compatible upstream releases are available and pass the same security and
compatibility checks. No change to MCPB CLI version/integrity, signing,
bundle inventory, manifest, Blob direct version, or Python runtime is made.

The audit gate now requires exit code zero, report version 2, all severity
counts zero, and no findings, without an allowlist or date-based bypass.
It retains the strict JSON form of `npm audit --audit-level=low` for malformed
report detection and logging. CI runs offline MCPB schema negative controls,
a mock Blob/OIDC request with no real credentials or network, the existing
site tests, and the existing manifest/pack/archive verifier.

## Historical rationale (no longer an authorization)

Reviewed 2026-10-06. Expires 2026-11-06 (the gate fails on that date).

Only [GHSA-86w9-cpqp-85rv](https://github.com/advisories/GHSA-86w9-cpqp-85rv)
is accepted, for `node-forge@1.4.0` through `@anthropic-ai/mcpb@2.1.2`.
Both were the latest published versions at review; no patched release was available.
This does not assert that node-forge is fixed or safe for signature verification.

## Reachability

- `.github/workflows/validation.yml` invokes `mcpb validate` and `mcpb pack`.
- MCPB 2.1.2 `dist/cli/cli.js` routes those commands to `validateManifest`
  and `packExtension`. The former reads JSON, validates schemas and checks icon
  bytes. The latter collects files and creates a ZIP with `fflate.zipSync`.
- The CLI imports `dist/node/sign.js`, but neither command calls its
  `verifyMcpbFile` function or node-forge RSA verification.
- `scripts/verify_mcpb.py` validates source pins, archive inventory, timestamps
  and hashes through Python's standard library. It does not verify signatures.
- `npm run mcpb:sign` uses `scripts/sign_mcpb.py`, which signs and verifies CMS
  using OpenSSL. Its existing test rejects tampered signed content.
- `.mcpbignore` excludes `node_modules`; the bundle verifier enforces that
  exclusion. The Python wheel does not include Node dependencies either.

## Validation evidence

The reviewed validate and pack commands passed with a Node preload that exits
86 on any access to `forge.pkcs7`, `forge.pki` or `forge.rsa`. A negative control
accessing `forge.pkcs7` exited 86. Bundle verification also passed. This confirms
those commands did not use the crypto APIs on the reviewed source and manifest.
The offline signing test separately verifies OpenSSL rejects tampered content.

## Previous enforcement and removal policy (superseded)

The former `scripts/audit_npm.py` ran a full npm audit at the low severity threshold.
It accepted only the exact advisory and its MCPB parent finding, exact installed
lockfile versions and paths, and no available fix. Other findings, changed
paths/versions, errors, unsupported reports and expiration failed the gate.
The raw audit report remains visible in CI. Branch protection is unchanged.

The prior policy required removal of the exception and restoration of plain `npm audit --audit-level=low` when an
upstream fix became available. That condition is now satisfied. Reassess before changing MCPB commands or adding any
node-forge consumer. Do not use MCPB's `sign`, `verify` or `info` commands under
this assessment; imported code alone does not establish runtime exposure.
