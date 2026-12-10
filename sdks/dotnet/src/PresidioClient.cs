using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Presidio.Client;

/// <summary>
/// Client for the PII Redaction Gateway.
///
/// NOTE on offsets: AnalyzerResultItem.Start/End are Python code-point offsets
/// computed server-side. Do NOT use them to slice .NET strings (UTF-16) -
/// redaction always happens on the server via RedactAsync().
/// </summary>
public sealed class PresidioClient : IDisposable
{
    private static readonly int[] Retryable = { 502, 503, 504 };

    private static readonly JsonSerializerOptions Json = new()
    {
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    };

    private readonly HttpClient _http;
    private readonly int _retries;
    private readonly bool _ownsClient;

    public PresidioClient(string baseUrl, string apiKey, TimeSpan? timeout = null, int retries = 2)
        : this(new HttpClient(), baseUrl, apiKey, timeout, retries, ownsClient: true)
    {
    }

    /// <summary>Use this overload with IHttpClientFactory in DI scenarios.</summary>
    public PresidioClient(HttpClient http, string baseUrl, string apiKey,
                          TimeSpan? timeout = null, int retries = 2, bool ownsClient = false)
    {
        _http = http;
        _ownsClient = ownsClient;
        _http.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");
        _http.Timeout = timeout ?? TimeSpan.FromSeconds(60);
        _http.DefaultRequestHeaders.Add("x-api-key", apiKey);
        _http.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        _retries = retries;
    }

    // -- Public API --------------------------------------------------------

    /// <summary>Detect PII entities in text. Pass an array for batch.</summary>
    public async Task<JsonElement> AnalyzeAsync(
        object text, string? policy = null, IEnumerable<string>? entities = null,
        double? scoreThreshold = null, string? language = null,
        CancellationToken ct = default)
    {
        var body = AnalyzeBody(text, policy, entities, scoreThreshold, language, null);
        return await SendAsync<JsonElement>(HttpMethod.Post, "v1/analyze", body, ct);
    }

    /// <summary>Analyze + anonymize in one call.</summary>
    public async Task<RedactResponse> RedactAsync(
        object text, string? policy = null, IEnumerable<string>? entities = null,
        double? scoreThreshold = null, string? language = null,
        IDictionary<string, OperatorConfig>? operators = null,
        CancellationToken ct = default)
    {
        var body = AnalyzeBody(text, policy, entities, scoreThreshold, language, operators);
        return await SendAsync<RedactResponse>(HttpMethod.Post, "v1/redact", body, ct);
    }

    /// <summary>Redact every string value in an arbitrary JSON payload.</summary>
    public async Task<RedactJsonResponse<T>> RedactJsonAsync<T>(
        T data, string? policy = null, bool redactKeys = false,
        IEnumerable<string>? entities = null,
        IDictionary<string, OperatorConfig>? operators = null,
        CancellationToken ct = default)
    {
        var body = new Dictionary<string, object?>
        {
            ["data"] = data,
            ["policy"] = policy,
            ["entities"] = entities,
            ["operators"] = operators,
            ["redact_keys"] = redactKeys,
        };
        return await SendAsync<RedactJsonResponse<T>>(HttpMethod.Post, "v1/redact-json", body, ct);
    }

    /// <summary>Redact PII found in an image (base64 in, base64 out).</summary>
    public async Task<string> RedactImageAsync(
        string imageBase64, IEnumerable<string>? entities = null, CancellationToken ct = default)
    {
        var body = new Dictionary<string, object?>
        {
            ["image"] = imageBase64,
            ["analyzer_entities"] = entities,
        };
        var res = await SendAsync<JsonElement>(HttpMethod.Post, "v1/redact-image", body, ct);
        return res.GetProperty("image").GetString()!;
    }

    /// <summary>Reverse an 'encrypt'-anonymized text back to plaintext.</summary>
    public async Task<JsonElement> DeanonymizeAsync(
        string text, IDictionary<string, OperatorConfig> deanonymizers,
        object anonymizerResults, CancellationToken ct = default)
    {
        var body = new Dictionary<string, object?>
        {
            ["text"] = text,
            ["deanonymizers"] = deanonymizers,
            ["anonymizer_results"] = anonymizerResults,
        };
        return await SendAsync<JsonElement>(HttpMethod.Post, "v1/deanonymize", body, ct);
    }

    /// <summary>Entities the analyzer can detect for a language.</summary>
    public async Task<List<string>> EntitiesAsync(string language = "en", CancellationToken ct = default)
        => await SendAsync<List<string>>(HttpMethod.Get, $"v1/entities?language={language}", null, ct);

    /// <summary>Available policy profile names on the gateway.</summary>
    public async Task<List<string>> PoliciesAsync(CancellationToken ct = default)
    {
        var res = await SendAsync<JsonElement>(HttpMethod.Get, "v1/policies", null, ct);
        return res.GetProperty("policies").EnumerateArray().Select(e => e.GetString()!).ToList();
    }

    /// <summary>Liveness of gateway + all backends (returns status map even when degraded, HTTP 503).</summary>
    public async Task<JsonElement> HealthAsync(CancellationToken ct = default)
    {
        using var response = await _http.GetAsync("v1/health", ct);
        var text = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<JsonElement>(text);
    }

    // -- Plumbing ----------------------------------------------------------

    private static Dictionary<string, object?> AnalyzeBody(
        object text, string? policy, IEnumerable<string>? entities,
        double? scoreThreshold, string? language,
        IDictionary<string, OperatorConfig>? operators)
        => new()
        {
            ["text"] = text,
            ["policy"] = policy,
            ["entities"] = entities,
            ["score_threshold"] = scoreThreshold,
            ["language"] = language,
            ["operators"] = operators,
        };

    private async Task<T> SendAsync<T>(HttpMethod method, string path, object? body, CancellationToken ct)
    {
        Exception? lastError = null;
        for (var attempt = 0; attempt <= _retries; attempt++)
        {
            using var request = new HttpRequestMessage(method, path);
            if (body is not null)
            {
                request.Content = JsonContent.Create(body, options: Json);
            }
            try
            {
                using var response = await _http.SendAsync(request, ct);
                if (Retryable.Contains((int)response.StatusCode) && attempt < _retries)
                {
                    await Task.Delay(250 * (attempt + 1), ct);
                    continue;
                }
                if (!response.IsSuccessStatusCode)
                {
                    throw await ToExceptionAsync(response, ct);
                }
                return (await response.Content.ReadFromJsonAsync<T>(Json, ct))!;
            }
            catch (HttpRequestException ex)
            {
                lastError = new PresidioException(0, "transport_error", ex.Message);
            }
            catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
            {
                lastError = new PresidioException(0, "timeout", ex.Message);
            }
            if (attempt < _retries)
            {
                await Task.Delay(250 * (attempt + 1), ct);
            }
        }
        throw lastError ?? new PresidioException(0, "unknown", "request failed");
    }

    private static async Task<PresidioException> ToExceptionAsync(HttpResponseMessage response, CancellationToken ct)
    {
        var status = (int)response.StatusCode;
        var text = await response.Content.ReadAsStringAsync(ct);
        try
        {
            var envelope = JsonSerializer.Deserialize<ErrorEnvelope>(text);
            if (envelope?.Error is { } err)
            {
                return new PresidioException(status, err.Code, err.Message, err.CorrelationId);
            }
        }
        catch (JsonException)
        {
            // fall through
        }
        return new PresidioException(status, "http_error", text);
    }

    public void Dispose()
    {
        if (_ownsClient)
        {
            _http.Dispose();
        }
    }
}
