using System.Text.Json.Serialization;

namespace Presidio.Client;

public sealed class AnalyzerResultItem
{
    [JsonPropertyName("entity_type")] public string EntityType { get; set; } = "";
    [JsonPropertyName("start")] public int Start { get; set; }
    [JsonPropertyName("end")] public int End { get; set; }
    [JsonPropertyName("score")] public double Score { get; set; }
    [JsonPropertyName("analysis_explanation")] public Dictionary<string, object?>? AnalysisExplanation { get; set; }
}

/// <summary>
/// Anonymizer operator. Use the static factories: Replace/Redact/Mask/Hash/Encrypt/EncryptRef.
/// </summary>
public sealed class OperatorConfig
{
    [JsonPropertyName("type")] public string Type { get; set; } = "";
    [JsonPropertyName("new_value"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? NewValue { get; set; }
    [JsonPropertyName("masking_char"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? MaskingChar { get; set; }
    [JsonPropertyName("chars_to_mask"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public int? CharsToMask { get; set; }
    [JsonPropertyName("from_end"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public bool? FromEnd { get; set; }
    [JsonPropertyName("hash_type"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? HashType { get; set; }
    [JsonPropertyName("key"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? Key { get; set; }
    [JsonPropertyName("key_ref"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? KeyRef { get; set; }

    public static OperatorConfig Replace(string newValue) => new() { Type = "replace", NewValue = newValue };
    public static OperatorConfig Redact() => new() { Type = "redact" };
    public static OperatorConfig Mask(string maskingChar, int charsToMask, bool fromEnd) =>
        new() { Type = "mask", MaskingChar = maskingChar, CharsToMask = charsToMask, FromEnd = fromEnd };
    public static OperatorConfig Hash(string hashType = "sha256") => new() { Type = "hash", HashType = hashType };
    /// <summary>Inline key - only allowed when the gateway has ALLOW_INLINE_KEYS=true.</summary>
    public static OperatorConfig Encrypt(string key) => new() { Type = "encrypt", Key = key };
    /// <summary>Preferred: key resolves server-side against the gateway keyring.</summary>
    public static OperatorConfig EncryptRef(string keyRef) => new() { Type = "encrypt", KeyRef = keyRef };
    public static OperatorConfig DecryptRef(string keyRef) => new() { Type = "decrypt", KeyRef = keyRef };
}

public sealed class RedactResult
{
    [JsonPropertyName("text")] public string Text { get; set; } = "";
    [JsonPropertyName("entities_found")] public List<AnalyzerResultItem> EntitiesFound { get; set; } = new();
    [JsonPropertyName("items")] public List<Dictionary<string, object?>> Items { get; set; } = new();
}

public sealed class RedactResponse
{
    [JsonPropertyName("text")] public string? Text { get; set; }
    [JsonPropertyName("texts")] public List<string>? Texts { get; set; }
    [JsonPropertyName("results")] public List<RedactResult> Results { get; set; } = new();
}

public sealed class RedactJsonResponse<T>
{
    [JsonPropertyName("data")] public T? Data { get; set; }
    [JsonPropertyName("strings_scanned")] public int StringsScanned { get; set; }
    [JsonPropertyName("entities_found")] public List<AnalyzerResultItem> EntitiesFound { get; set; } = new();
}

internal sealed class ErrorEnvelope
{
    [JsonPropertyName("error")] public ErrorBody? Error { get; set; }
}

internal sealed class ErrorBody
{
    [JsonPropertyName("code")] public string Code { get; set; } = "http_error";
    [JsonPropertyName("message")] public string Message { get; set; } = "";
    [JsonPropertyName("correlation_id")] public string? CorrelationId { get; set; }
}
