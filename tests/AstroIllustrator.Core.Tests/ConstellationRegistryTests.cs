using System.Text.Json;
using AstroIllustrator.Core;
using Xunit;

public sealed class ConstellationRegistryTests
{
    [Fact]
    public void Generated_sets_equal_registry_at_every_capability_level_and_scene()
    {
        string root = Path.GetFullPath("../../../../../", AppContext.BaseDirectory);
        using var registry = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "renderer", "catalogs", "constellations-v1.json")));
        using var terminology = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "renderer", "catalogs", "terminology-v1.json")));
        using var catalog = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "renderer", "catalogs", "bright-hyg-v41.json")));
        var entries = registry.RootElement.GetProperty("constellations").EnumerateArray().ToArray();
        static string Code(JsonElement e) => e.GetProperty("code").GetString()!;
        static bool Scene(JsonElement e, string scene) => e.GetProperty("capabilities").GetProperty("scenes")
            .EnumerateArray().Any(s => s.GetString() == scene);
        static void Same(IEnumerable<string> expected, IEnumerable<string> actual) =>
            Assert.Equal(expected.Order(StringComparer.Ordinal), actual.Order(StringComparer.Ordinal));
        Assert.Equal(88, entries.Length);
        Same(entries.Select(Code), ConstellationRegistry.RecognisedCodes);
        Same(terminology.RootElement.GetProperty("constellations").EnumerateArray().Select(e => e.GetProperty("id").GetString()!), ConstellationRegistry.RecognisedCodes);
        Same(catalog.RootElement.GetProperty("stars").EnumerateArray().Select(e => e.GetProperty("constellation").GetString()!).Distinct(), ConstellationRegistry.RecognisedCodes);
        Same(entries.Where(e => e.GetProperty("lineSets").GetArrayLength() > 0).Select(Code), ConstellationRegistry.LineDefinitionCodes);
        Same(entries.Where(e => e.GetProperty("capabilities").GetProperty("scenes").GetArrayLength() > 0).Select(Code), ConstellationRegistry.RenderingCodes);
        Same(entries.Where(e => e.GetProperty("boundary").GetProperty("available").GetBoolean()).Select(Code), ConstellationRegistry.BoundaryCodes);
        foreach (string scene in new[] { "SingleConstellation", "MultipleConstellations", "HorizonView", "Asterism", "Unknown" })
        {
            Same(entries.Where(e => Scene(e, scene)).Select(Code), ConstellationRegistry.ConstellationCodesForScene(scene));
            Same(registry.RootElement.GetProperty("asterisms").EnumerateArray().Where(e => Scene(e, scene)).Select(Code),
                ConstellationRegistry.AsterismCodesForScene(scene));
        }
        Same(registry.RootElement.GetProperty("asterisms").EnumerateArray().Where(e => Scene(e, "Asterism")).Select(Code), ConstellationRegistry.AsterismCodes);
        foreach (string projection in new[] { "Gnomonic", "AltitudeAzimuth", "Unknown" })
        {
            static bool Supports(JsonElement e, string projection) => e.GetProperty("capabilities").GetProperty("projections")
                .EnumerateArray().Any(p => p.GetString() == projection);
            Same(entries.Where(e => Supports(e, projection)).Select(Code), ConstellationRegistry.ConstellationCodesForProjection(projection));
            Same(registry.RootElement.GetProperty("asterisms").EnumerateArray().Where(e => Supports(e, projection)).Select(Code),
                ConstellationRegistry.AsterismCodesForProjection(projection));
        }
    }

    [Fact]
    public void Recognised_but_unrenderable_codes_are_rejected_per_scene()
    {
        foreach (string code in ConstellationRegistry.RecognisedCodes)
        {
            var request = new IllustrationRequest { SkyChart = new() { ConstellationCode = code } };
            Assert.Equal(!ConstellationRegistry.ConstellationCodesForScene("SingleConstellation").Contains(code),
                IllustrationValidator.Validate(request).Any(i => i.Field == "skyChart.constellationCodes"));
            var proposal = ChartProposalValidation.Check(new() { Scene = "SingleConstellation", ConstellationCodes = [code] }, "test");
            Assert.Equal(!ConstellationRegistry.ConstellationCodesForScene("SingleConstellation").Contains(code), proposal.Status == "Invalid");
        }
    }
}
