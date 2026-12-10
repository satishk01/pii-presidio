namespace Presidio.Client;

/// <summary>Error returned by the gateway or raised on transport failure.</summary>
public sealed class PresidioException : Exception
{
    public int Status { get; }
    public string Code { get; }
    public string? CorrelationId { get; }

    public PresidioException(int status, string code, string message, string? correlationId = null)
        : base(message)
    {
        Status = status;
        Code = code;
        CorrelationId = correlationId;
    }
}
