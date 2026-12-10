// Test project: create with `dotnet new xunit -n Presidio.Client.Tests` and
// add a project reference to ../Presidio.Client.csproj.
// The stub server below uses HttpListener so no extra packages are needed.

using System.Net;
using System.Text;
using Xunit;

namespace Presidio.Client.Tests;

public sealed class PresidioClientTests
{
    private static async Task<HttpListener> StartStubAsync(
        int status, string body,
        List<(string Path, string? ApiKey, string Body)> captured)
    {
        var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{GetFreePort()}/");
        listener.Start();
        _ = Task.Run(async () =>
        {
            while (listener.IsListening)
            {
                HttpListenerContext ctx;
                try { ctx = await listener.GetContextAsync(); }
                catch { break; }

                using var reader = new StreamReader(ctx.Request.InputStream);
                captured.Add((ctx.Request.Url!.LocalPath,
                              ctx.Request.Headers["x-api-key"],
                              await reader.ReadToEndAsync()));
                var bytes = Encoding.UTF8.GetBytes(body);
                ctx.Response.StatusCode = status;
                ctx.Response.ContentType = "application/json";
                await ctx.Response.OutputStream.WriteAsync(bytes);
                ctx.Response.Close();
            }
        });
        return listener;
    }

    private static int GetFreePort()
    {
        var l = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0);
        l.Start();
        var port = ((IPEndPoint)l.LocalEndpoint).Port;
        l.Stop();
        return port;
    }

    [Fact]
    public async Task RedactMapsResponseAndSendsKey()
    {
        var captured = new List<(string, string?, string)>();
        using var listener = await StartStubAsync(200,
            "{\"text\":\"<PERSON> went home\",\"results\":[{\"text\":\"<PERSON> went home\"," +
            "\"entities_found\":[{\"entity_type\":\"PERSON\",\"start\":0,\"end\":4,\"score\":0.9}],\"items\":[]}]}",
            captured);
        var baseUrl = listener.Prefixes.First();
        using var client = new PresidioClient(baseUrl, "test-key");

        var res = await client.RedactAsync("John went home");

        Assert.Equal("<PERSON> went home", res.Text);
        Assert.Equal("PERSON", res.Results[0].EntitiesFound[0].EntityType);
        Assert.Equal("/v1/redact", captured[0].Item1);
        Assert.Equal("test-key", captured[0].Item2);
    }

    [Fact]
    public async Task ErrorBodyMapsToPresidioException()
    {
        var captured = new List<(string, string?, string)>();
        using var listener = await StartStubAsync(400,
            "{\"error\":{\"code\":\"unknown_policy\",\"message\":\"unknown policy\",\"correlation_id\":\"c-1\"}}",
            captured);
        using var client = new PresidioClient(listener.Prefixes.First(), "k");

        var ex = await Assert.ThrowsAsync<PresidioException>(() => client.RedactAsync("x", "nope"));

        Assert.Equal(400, ex.Status);
        Assert.Equal("unknown_policy", ex.Code);
        Assert.Equal("c-1", ex.CorrelationId);
    }
}
