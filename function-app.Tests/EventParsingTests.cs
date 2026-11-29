using System.Text.Json;
using Microsoft.Extensions.Logging.Abstractions;

namespace function_app.Tests;

// Covers EventHubsTrigger.ParseVehicleEvent against the shared wire-format fixture
// (contracts/vehicle-event.sample.json), which the generator's tests also check.
public class EventParsingTests
{
    private static readonly string Sample = File.ReadAllText(
        Path.Combine(AppContext.BaseDirectory, "vehicle-event.sample.json"));

    private static VehiclePosition? Parse(string json) =>
        new EventHubsTrigger(NullLogger<EventHubsTrigger>.Instance).ParseVehicleEvent(json);

    private static string Without(string field)
    {
        var node = System.Text.Json.Nodes.JsonNode.Parse(Sample)!.AsObject();
        node.Remove(field);
        return node.ToJsonString();
    }

    [Fact]
    public void ParsesEveryFieldOfTheSharedFixture()
    {
        using var expected = JsonDocument.Parse(Sample);
        var root = expected.RootElement;

        var position = Parse(Sample);

        Assert.NotNull(position);
        Assert.Equal(root.GetProperty("agency").GetString(), position!.Agency);
        Assert.Equal(root.GetProperty("routeTag").GetString(), position.RouteTag);
        Assert.Equal(root.GetProperty("vehicleId").GetString(), position.VehicleId);
        Assert.Equal(root.GetProperty("lat").GetDouble(), position.Lat);
        Assert.Equal(root.GetProperty("lon").GetDouble(), position.Lon);
        Assert.Equal(root.GetProperty("heading").GetDouble(), position.Heading);
        Assert.Equal(root.GetProperty("speedKmHr").GetDouble(), position.SpeedKmHr);
        Assert.Equal(root.GetProperty("predictable").GetBoolean(), position.Predictable);
        // DateTime.Parse converts an offset timestamp to local time; compare the instant.
        Assert.Equal(
            DateTimeOffset.Parse(root.GetProperty("timestamp").GetString()!).UtcDateTime,
            position.Timestamp.ToUniversalTime());
    }

    [Fact]
    public void MissingPredictableDefaultsToTrue()
    {
        var position = Parse(Without("predictable"));

        Assert.NotNull(position);
        Assert.True(position!.Predictable);
    }

    [Theory]
    [InlineData("agency")]
    [InlineData("vehicleId")]
    [InlineData("lat")]
    [InlineData("timestamp")]
    public void MissingRequiredFieldReturnsNull(string field)
    {
        Assert.Null(Parse(Without(field)));
    }

    [Theory]
    [InlineData("not json")]
    [InlineData("{\"agency\":")]
    [InlineData("")]
    public void MalformedPayloadReturnsNullWithoutThrowing(string payload)
    {
        Assert.Null(Parse(payload));
    }
}
