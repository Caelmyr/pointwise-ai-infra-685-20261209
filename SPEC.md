# Workshop contract

The terminal is invoked as `python3.11 -m texture_track --archive shift.sqlite`. Each line is one UTF-8 JSON object. Each reply contains `ok` and the reply fields or an `error` string. Commands are processed in order and rejected commands leave existing records intact. Up to 4,194,304 bytes before LF are legal. A line at EOF can be processed without LF. An oversized record is discarded up to the next LF.

## Measured stock

- `measure` takes `profile` and `readings`, an array of 1–50,000 `[group,weight,probe_a,probe_b]` entries. Each probe has four readings from the same equally spaced stops. Heights are signed integer ticks between −10,000,000 and 10,000,000. Weight is a positive integer up to 1,000,000. A registered profile supports up to 128 groups. Measuring the same profile again replaces the live readings and increments its revision.
- `inspect` takes `profile` and shows the number of paired readings, current revision, and per-group per-band weight and individual probe energy accumulators. Identifiers are short ASCII names containing letters, digits, dots, hyphens and underscores and begin with a letter or digit.

## Workshop and fixtures

- `fixture` takes `fixture`, `nominal`, and optional `available` (default `true`). Nominal phase is 0–3 relative quarter turns.
- `order` takes `job`, `profile`, up to 32 authorized `fixtures`, and up to 96 unique `checks` in their desired output order. Checks have `check`, `group`, `band`, `limit`, and optional `gain` (default 1). Supported bands are 1 and 2. Nonnegative limits and gain can use an integer or exact nonnegative text such as `"0.25"` or `"1/4"`. Gain is in [0,64]. Numeric outputs use reduced rational strings.
- `preview` takes `job` and gives currently available fixture proposals and the associated grade at nominal phase. Nothing is installed during preview.
- `fit` takes `job`, `fixture`, and `alignment` with a unique `token` and readings `reference` and `mark` from 0–3. The latter two give the actual relative quarter turns as the mark minus the reference, wrapping modulo four. Fit consumes the fixture atomically and saves the profile revision, witnessed mounting and facts in force. A job has one mounting. Do not reuse an observation token for a different mounting.
- `publish` takes `job` and issues eligible (`eligible`) and unqualified (`held`) outcomes against the approved limit using the actual mounting. Equality is eligible. The archived publication is durable and returned again on a repeat. Preview cannot issue a publication. `receipt` takes `job` and gives the original publication when issued.

## Units and archival audit

On each pair, read A and B in the given four-stop order. The real and imaginary components for band 1 are the first height minus the third, and the fourth minus the second. Band 2 is real-valued and uses alternating signs starting positive. Rotate B by a number of quarter turns equal to the alignment delay times the band. Apply the rational gain to B. The measured residual is the squared complex-distance from A to that adjusted B. The grade uses the weighted mean of the residuals of corresponding probe pairs in the given group. No rounding is used before comparing the mean with the contractual limit.

- `audit` takes `job`, `check`, `delay` (0–3), and optional `gain`. For an already published job, it reads the actual mounted profile revision with those requested audit conditions. This does not issue a new publication. For older marginal-only archives, results may be `pending` rather than resolving an unsupported power.
- `audit_many` takes a list `requests` of up to 128 audit records for one `job`, applies the same checks, and retains their input order. Repeating the same mathematical query in one request is an error.
- `check` reconciles a job's mounting, evidence and publication. `history` lists the original job publications. `ping` returns `ready`.

`compare` takes `left_job` and `right_job` to compare published checks by identifier. It distinguishes changed power under the same settings from a changed test condition, a replaced check, or a check appearing on only one report.
