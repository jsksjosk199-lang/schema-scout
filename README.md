# Schema Scout

Compare the shape of two JSON Lines samples. See added fields, removed fields, different types, and changes in which records carry a field. The report keeps example values out of the output.

Requires Python 3.10 or newer. From the repository directory, run the bundled example.

```sh
python -m schema_scout examples/before.jsonl examples/after.jsonl
```

The example shows the `amount` type moving from integer to string and `meta.channel` appearing on one of two objects. Optional fields show the number of times they appeared beside the number of parent objects where they could appear.

```sh
python -m pip install .
schema-scout baseline.jsonl candidate.jsonl --format json --fail-on-change
```

- Object fields show occurrences per eligible parent object. If a parent also contains `null` or strings, those occurrences are excluded from the field denominator.
- A `[*]` step summarizes all elements at that array location. Empty arrays contribute zero elements. In JSON reports, `null` marks that step, and strings represent object field names.
- Presence is reported as `always`, `sometimes`, or `unobserved`. A difference in counts alone leaves the comparison unchanged if presence and the set of observed types stay the same.
- Missing fields and explicit `null` appear separately. A number written without a decimal point or exponent is `integer`, and other number tokens are `number`.
- Markdown is the default. JSON adds per-type counts for changed paths. `--fail-on-change` returns `1` for differences and `2` for invalid inputs. Successful comparisons return `0` by default.

The comparison infers shape from the supplied samples. A missing path means the tool did not observe it in that sample. It reads one UTF-8 JSON record at a time and keeps counts for unique paths in memory. Blank lines and duplicate object fields raise input errors. Property names appear in reports, so review them before sharing data with sensitive field names.

Run the tests with `python -m unittest discover -s tests`.
