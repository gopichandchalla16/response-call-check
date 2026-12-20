# response-call-check

Check the function calls requested by an AI agent before merging a prompt change. This small Python CLI compares saved OpenAI Responses API output against an ordered list of expected calls. It runs locally with the standard library, without an API key, network request or tool execution.

A support agent should look up order 42. What if it looks up order 43 and also asks to cancel it? The included regression fixture catches both mistakes.

## Try it in a minute

Use Python 3.11 or newer. From the repository root, run:

```sh
python callcheck.py examples/pass.jsonl
python callcheck.py examples/regression.jsonl
```

The first command prints `2/2 passed`. The second deliberately exits with status 1:

```text
Line 1 call 1: arguments differ | call 2: unexpected function call
0/1 passed
```

## Run from another project

In an activated Python 3.11+ virtual environment, install from your local clone.

```sh
python -m pip install /path/to/response-call-check
response-call-check private-fixtures/orders.jsonl --json
```

Replace the example paths with your clone and saved cases. Installation may download build tools. The installed command has no runtime dependencies beyond Python. In CI, run it after your application records fresh responses for a fixed set of test inputs. A nonzero exit stops the job.

## Check your own workflow

Save one object per line in a local UTF-8 JSONL file. Use synthetic data or remove sensitive values from both sides before sharing a case.

```json
{"expected":[{"name":"lookup_order","arguments":{"order":42}}],"response":{"status":"completed","output":[{"type":"function_call","call_id":"a","name":"lookup_order","arguments":"{\"order\":42}"}]}}
```

The expected arguments are an object. The recorded arguments are a JSON string, as in the [Responses API function calling guide](https://developers.openai.com/api/docs/guides/function-calling/). To record a response from the Python SDK, use `response.model_dump(mode="json")` for the response field. Keep private fixtures out of Git.

```sh
python callcheck.py examples/pass.jsonl --json
python -m unittest
```

| Exit | Meaning |
| --- | --- |
| 0 | Every case matched |
| 1 | At least one recorded response failed a check |
| 2 | Invalid input, empty file or command-line error |

## Check SDK compatibility

Run `uv run --with openai==3.74.1 python -m unittest` to include the optional SDK test. It feeds a synthetic HTTP response through the Python SDK, saves the parsed output in memory and checks the order ID. The test never contacts OpenAI. Installing dependencies may require network access.

After changing a prompt, record fresh output with the same inputs and keep the expected calls fixed. Running the checker on old recordings only tests those recordings.

## What counts as a match?

- Function names, order, number and argument values must match. Object key order is ignored. Array order matters. The comparison distinguishes `true`, `1` and `1.0`. Decimal values compare exactly, so `1.20` matches `1.2` while `1.0000000000000001` differs from `1.0`. Numbers that overflow a Python float are rejected when written with a fraction or exponent.
- Each call needs a unique nonempty call ID within its response. A supplied status must be completed.
- An empty expected list tests that no function call was requested. Messages and reasoning are ignored. Unsupported output types fail the check.
- Reports omit argument values. The input files themselves may still contain sensitive data.

This checks one recorded response per case. It does not evaluate text quality, tool results or multi-turn behavior. Strict ordering may be unsuitable for independent parallel calls. A matching fixture does not prove an agent is safe to deploy.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for a first task. Independent project, unaffiliated with OpenAI. Initial implementation and tests developed with Codex assistance. [MIT license](LICENSE).
