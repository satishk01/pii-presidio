# YourOrg.Presidio.Client

.NET client for the PII Redaction Gateway. `HttpClient` + `System.Text.Json`, .NET 8.

```csharp
using Presidio.Client;

using var pii = new PresidioClient("http://localhost:8080", apiKey);

// one call: detect + redact
var out_ = await pii.RedactAsync("John Smith, john@acme.com");
Console.WriteLine(out_.Text); // "<PERSON>, <EMAIL_ADDRESS>"

// batch
var batch = await pii.RedactAsync(new[] { "a@b.com", "no pii" });

// JSON payloads
var rec = await pii.RedactJsonAsync(new { user = new { email = "a@b.com" } });

// policy + reversible encryption via server-side keyring
var enc = await pii.RedactAsync("SSN 449-72-1936", policy: "reversible",
    operators: new Dictionary<string, OperatorConfig> {
        ["US_SSN"] = OperatorConfig.EncryptRef("default"),
    });
```

DI-friendly: `services.AddHttpClient<PresidioClient>()` and use the
`PresidioClient(HttpClient, ...)` overload.

Errors: `PresidioException` with `Status`, `Code`, `CorrelationId`.

**Offsets caveat:** `AnalyzerResultItem.Start/End` are Python code-point
offsets - never slice .NET strings with them; use `RedactAsync` so the server
does the cutting.
