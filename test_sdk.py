"""Exercise the SDK's response parsing with an in-memory HTTP transport."""

import unittest

from callcheck import check

try:
    import openai
except ModuleNotFoundError as exc:
    if exc.name != "openai":
        raise
    openai = None


@unittest.skipIf(openai is None, "optional OpenAI SDK test")
class SDKTest(unittest.TestCase):
    def test_recorded_call(self):
        import httpx2

        def reply(request):
            self.assertEqual(request.url.path, "/v1/responses")
            return httpx2.Response(
                200,
                json={
                    "id": "resp_test",
                    "object": "response",
                    "status": "completed",
                    "output": [
                        {
                            "id": "fc_test",
                            "type": "function_call",
                            "call_id": "call_test",
                            "name": "lookup_order",
                            "arguments": '{"order":42}',
                            "status": "completed",
                        }
                    ],
                },
            )

        with openai.OpenAI(
            api_key="unused",
            base_url="https://example.invalid/v1",
            http_client=httpx2.Client(transport=httpx2.MockTransport(reply)),
        ) as client:
            response = client.responses.create(model="mock", input="Check order 42")
        case = {
            "response": response.model_dump(mode="json"),
            "expected": [{"name": "lookup_order", "arguments": {"order": 42}}],
        }
        self.assertEqual(check(case), [])
        case["expected"][0]["arguments"]["order"] = 43
        self.assertEqual(check(case), ["call 1: arguments differ"])
