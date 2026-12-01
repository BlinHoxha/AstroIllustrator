using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using AstroIllustrator.Infrastructure;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public sealed class ConstellationCapabilitiesTests
{
    private static string Repo => Path.GetFullPath("../../../../../", AppContext.BaseDirectory);
    private sealed class Factory(bool native = false) : WebApplicationFactory<Program>
    {
        public string Root { get; } = Path.Combine(Path.GetTempPath(), "astro-registry-" + Guid.NewGuid().ToString("N"));
        protected override void ConfigureWebHost(IWebHostBuilder builder)
        {
            foreach (string source in Directory.EnumerateFiles(Path.Combine(Repo, "renderer"), "*", SearchOption.AllDirectories)
                .Where(x => x.EndsWith(".py") || x.EndsWith(".json")))
            {
                string target = Path.Combine(Root, "renderer", Path.GetRelativePath(Path.Combine(Repo, "renderer"), source));
                Directory.CreateDirectory(Path.GetDirectoryName(target)!);
                File.Copy(source, target);
            }
            if (native)
            {
                string path = Path.Combine(Root, "renderer", "catalogs", "constellations-v1.json");
                var registry = JsonNode.Parse(File.ReadAllText(path))!;
                var fixture = JsonNode.Parse(File.ReadAllText(Path.Combine(Repo, "renderer", "tests", "fixtures", "registry-native-definition.json")))!;
                var entry = registry["constellations"]!.AsArray().Single(e => e!["code"]!.GetValue<string>() == "AND")!;
                entry["principalStars"] = fixture["principalStars"]!.DeepClone();
                entry["lineSets"] = new JsonArray(fixture["lineSet"]!.DeepClone());
                entry["capabilities"] = fixture["capabilities"]!.DeepClone();
                File.WriteAllText(path, registry.ToJsonString());
            }
            builder.UseSetting("WorkspaceRoot", Root);
            builder.UseSetting("Renderer:PythonExecutable", Path.Combine(Repo, ".venv", OperatingSystem.IsWindows() ? "Scripts/python.exe" : "bin/python"));
        }
        protected override void Dispose(bool disposing)
        {
            base.Dispose(disposing);
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            if (Directory.Exists(Root)) Directory.Delete(Root, true);
        }
    }

    [Fact]
    public async Task Capability_endpoint_lists_all_identities_and_distinguishes_executable_scenes()
    {
        using var factory = new Factory();
        using var client = factory.CreateClient();
        var response = await client.GetAsync("/api/capabilities/constellations");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var data = JsonNode.Parse(await response.Content.ReadAsStringAsync())!;
        Assert.Equal("1.0.0", data["schemaVersion"]!.GetValue<string>());
        Assert.Equal(88, data["constellations"]!.AsArray().Count);
        Assert.Single(data["asterisms"]!.AsArray());
        var actual = JsonSerializer.Deserialize<ConstellationRegistryResponse>(data.ToJsonString(), PythonRendererClient.JsonOptions)!;
        Assert.Equal(5, actual.Constellations.Count(e => e.LineDefinitions.Available));
        Assert.Equal(5, actual.Constellations.Count(e => e.Rendering.Scenes.Count > 0));
        Assert.All(actual.Constellations, e => Assert.False(e.Boundary.Available));
        Assert.All(actual.Constellations.Where(e => e.Rendering.Scenes.Count == 0), e => Assert.Empty(e.Projections));
        var orion = actual.Constellations.Single(e => e.Code == "ORI");
        Assert.Contains("SingleConstellation", orion.Rendering.Scenes);
        Assert.Contains("Gnomonic", orion.Projections);
        Assert.Contains("AltitudeAzimuth", orion.Projections);
        Assert.Contains("SummerTriangle", actual.Constellations.Single(e => e.Code == "LYR").Asterisms);
        Assert.Equal("approved", orion.Names.AlbanianStatus);
        var andromeda = actual.Constellations.Single(e => e.Code == "AND");
        Assert.Equal(andromeda.Names.International, andromeda.Names.Albanian);
    }

    [Fact]
    public async Task Existing_endpoint_bytes_equal_serialized_legacy_responses_including_edges()
    {
        using var factory = new Factory();
        using var client = factory.CreateClient();
        using var legacy = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(Repo, "renderer", "catalogs", "scene-definitions-v1.json")));
        var constellations = legacy.RootElement.GetProperty("constellations").Deserialize<ConstellationResponse[]>(PythonRendererClient.JsonOptions)!;
        var asterisms = legacy.RootElement.GetProperty("asterisms").Deserialize<AsterismResponse[]>(PythonRendererClient.JsonOptions)!;
        Assert.Equal(JsonSerializer.SerializeToUtf8Bytes(constellations, PythonRendererClient.JsonOptions), await client.GetByteArrayAsync("/api/constellations"));
        Assert.Equal(JsonSerializer.SerializeToUtf8Bytes(asterisms, PythonRendererClient.JsonOptions), await client.GetByteArrayAsync("/api/asterisms"));
    }

    [Fact]
    public async Task Fixture_native_definition_changes_endpoint_data_and_keeps_OpenApi_identical()
    {
        using var legacyFactory = new Factory();
        using var nativeFactory = new Factory(native: true);
        using var legacyClient = legacyFactory.CreateClient();
        using var nativeClient = nativeFactory.CreateClient();
        var baseline = await legacyClient.GetStringAsync("/api/capabilities/constellations");
        var changed = await nativeClient.GetStringAsync("/api/capabilities/constellations");
        Assert.NotEqual(baseline, changed);
        var native = JsonSerializer.Deserialize<ConstellationRegistryResponse>(changed, PythonRendererClient.JsonOptions)!;
        Assert.Contains("SingleConstellation", native.Constellations.Single(e => e.Code == "AND").Rendering.Scenes);
        var resolved = new RegistryCatalog(nativeFactory.Root);
        Assert.Equal(new[] { 677, 5447 }, Assert.Single(((ConstellationResponse)resolved.Resolve("constellation", "AND")).Edges));
        Assert.IsType<AsterismResponse>(resolved.Resolve("asterism", "SummerTriangle"));
        Assert.True(JsonNode.DeepEquals(JsonNode.Parse(await legacyClient.GetStringAsync("/openapi/v1.json")),
            JsonNode.Parse(await nativeClient.GetStringAsync("/openapi/v1.json"))));
        var document = JsonNode.Parse(await nativeClient.GetStringAsync("/openapi/v1.json"))!;
        Assert.NotNull(document["paths"]!["/api/capabilities/constellations"]);
        var chart = document["components"]!["schemas"]!["SkyChartRequest"]!["properties"]!;
        Assert.Null(chart["constellationCode"]!["enum"]);
        Assert.Equal("string", chart["constellationCode"]!["type"]!.GetValue<string>());
        Assert.Null(chart["asterismCode"]!["enum"]);
    }

    [Fact]
    public void Resolver_rejects_missing_and_ambiguous_legacy_sources()
    {
        string path = Path.Combine(Repo, "renderer", "catalogs", "constellations-v1.json");
        foreach (bool duplicate in new[] { false, true })
        {
            string root = Path.Combine(Path.GetTempPath(), "registry-invalid-" + Guid.NewGuid().ToString("N"));
            string catalogs = Path.Combine(root, "renderer", "catalogs");
            Directory.CreateDirectory(catalogs);
            try
            {
                File.Copy(path, Path.Combine(catalogs, "constellations-v1.json"));
                File.Copy(Path.Combine(Repo, "renderer", "catalogs", "terminology-v1.json"), Path.Combine(catalogs, "terminology-v1.json"));
                var legacy = JsonNode.Parse(File.ReadAllText(Path.Combine(Repo, "renderer", "catalogs", "scene-definitions-v1.json")))!;
                var entries = legacy["constellations"]!.AsArray();
                if (duplicate) entries.Add(entries[0]!.DeepClone()); else entries.RemoveAt(0);
                File.WriteAllText(Path.Combine(catalogs, "scene-definitions-v1.json"), legacy.ToJsonString());
                Assert.Throws<InvalidDataException>(() => new RegistryCatalog(root));
            }
            finally { Directory.Delete(root, true); }
        }
    }
}
