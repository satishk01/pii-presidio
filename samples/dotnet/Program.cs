using System.Text.Json;
using Presidio.Client;

// .NET demo for the PII Redaction Gateway.
//   GATEWAY_URL=http://<ec2-ip>:8080 GATEWAY_API_KEY=<key> dotnet run

var gatewayUrl = Environment.GetEnvironmentVariable("GATEWAY_URL") ?? "http://localhost:8080";
var apiKey = Environment.GetEnvironmentVariable("GATEWAY_API_KEY") ?? "dev-local-key-change-me";
var data = JsonDocument.Parse(await File.ReadAllTextAsync("../data/demo-payloads.json"));

using var pii = new PresidioClient(gatewayUrl, apiKey);

void Banner(string t) => Console.WriteLine($"\n{new string('=', 60)}\n  {t}\n{new string('=', 60)}");

Banner("1. Health check");
Console.WriteLine(await pii.HealthAsync());

Banner("2. Available policy profiles");
Console.WriteLine(string.Join(", ", await pii.PoliciesAsync()));

Banner("3. Redact a single text");
var single = data.RootElement.GetProperty("single_text").GetString()!;
var redacted = await pii.RedactAsync(single);
Console.WriteLine("IN : " + single);
Console.WriteLine("OUT: " + redacted.Text);
Console.WriteLine("found: " + string.Join(", ",
    redacted.Results[0].EntitiesFound.Select(e => e.EntityType)));

Banner("4. Redact a batch of texts");
var batch = data.RootElement.GetProperty("batch_texts")
    .EnumerateArray().Select(e => e.GetString()!).ToList();
var batchOut = await pii.RedactAsync(batch);
for (var i = 0; i < batch.Count; i++)
    Console.WriteLine($"  {batch[i]}\n    -> {batchOut.Texts![i]}");

Banner("5. Redact a JSON payload (recursive)");
var payload = new
{
    customer = new { name = "Fatima Khan", email = "fatima.khan@shop.co" },
    notes = "Called from 07700 900123 on Tuesday",
    order_total = 149.99,
    vip = true,
};
var rec = await pii.RedactJsonAsync(payload);
Console.WriteLine("OUT: " + JsonSerializer.Serialize(rec.Data));
Console.WriteLine($"strings scanned: {rec.StringsScanned}");

Banner("6. Strict policy (max recall)");
var strict = await pii.RedactAsync("Q3 review on Friday for John Smith", policy: "strict");
Console.WriteLine("OUT: " + strict.Text);

Banner("7. Reversible encryption (encrypt -> deanonymize)");
var enc = await pii.RedactAsync(
    data.RootElement.GetProperty("encrypt_text").GetString()!,
    entities: new[] { "US_SSN", "CREDIT_CARD" },
    operators: new Dictionary<string, OperatorConfig> {
        ["DEFAULT"] = OperatorConfig.EncryptRef("default"),
    });
Console.WriteLine("encrypted: " + enc.Text);
var dec = await pii.DeanonymizeAsync(
    enc.Text!,
    new Dictionary<string, OperatorConfig> { ["DEFAULT"] = OperatorConfig.DecryptRef("default") },
    enc.Results[0].Items);
Console.WriteLine("decrypted: " + dec.GetProperty("text").GetString());

Banner("8. Redact an image (PII text inside a PNG)");
try
{
    var b64 = Convert.ToBase64String(await File.ReadAllBytesAsync("../data/pii-sample.png"));
    var redactedImg = await pii.RedactImageAsync(b64);
    await File.WriteAllBytesAsync("redacted-image.png", Convert.FromBase64String(redactedImg));
    Console.WriteLine("redacted image written to redacted-image.png");
}
catch (PresidioException e)
{
    Console.WriteLine($"image redactor unavailable ({e.Status} {e.Code})");
}

Banner("9. Error handling demo");
try
{
    await pii.RedactAsync("x", policy: "does-not-exist");
}
catch (PresidioException e)
{
    Console.WriteLine($"caught PresidioException: status={e.Status} code={e.Code} correlation_id={e.CorrelationId}");
}

Console.WriteLine("\nDemo complete.");
