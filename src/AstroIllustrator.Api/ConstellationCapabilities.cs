using System.Text.Json;
using AstroIllustrator.Core;

public sealed record RegistryNames(string International, string Albanian, string AlbanianStatus);
public sealed record LineDefinitionsCapability(bool Available, IReadOnlyList<string> LineSetIds);
public sealed record BoundaryCapability(bool Available, string? DatasetRef);
public sealed record RenderingCapability(IReadOnlyList<string> Scenes);
public sealed record ConstellationCapability(string Iau, string Code, string Latin, RegistryNames Names,
    LineDefinitionsCapability LineDefinitions, BoundaryCapability Boundary, RenderingCapability Rendering,
    IReadOnlyList<string> Projections, IReadOnlyList<string> Asterisms);
public sealed record AsterismRegistryCapability(string Code, RegistryNames Names, IReadOnlyList<string> ParentConstellations,
    RenderingCapability Rendering, IReadOnlyList<string> Projections);
public sealed record ConstellationRegistryResponse(string SchemaVersion, string RegistryVersion,
    IReadOnlyList<ConstellationCapability> Constellations, IReadOnlyList<AsterismRegistryCapability> Asterisms);

/// <summary>One resolution path for legacy and native definitions. Generated code contains no edges.</summary>
public sealed class RegistryCatalog
{
    private readonly JsonElement registry;
    private readonly JsonElement legacy;
    private readonly Dictionary<string, JsonElement> terms;
    private readonly Dictionary<(string Kind, string Code), JsonElement> entries = [];
    public ConstellationRegistryResponse Capabilities { get; }
    public ConstellationResponse[] Constellations { get; }
    public AsterismResponse[] Asterisms { get; }

    public RegistryCatalog(string root)
    {
        string catalogs = Path.Combine(root, "renderer", "catalogs");
        static JsonElement Read(string path)
        {
            using var document = JsonDocument.Parse(File.ReadAllBytes(path));
            return document.RootElement.Clone();
        }
        registry = Read(Path.Combine(catalogs, "constellations-v1.json"));
        legacy = Read(Path.Combine(catalogs, "scene-definitions-v1.json"));
        var terminology = Read(Path.Combine(catalogs, "terminology-v1.json"));
        terms = terminology.GetProperty("constellations").EnumerateArray()
            .Concat(terminology.GetProperty("asterisms").EnumerateArray()).ToDictionary(x => String(x, "id"));
        foreach (string kind in new[] { "constellation", "asterism" })
            foreach (var entry in registry.GetProperty(kind + "s").EnumerateArray())
                if (!entries.TryAdd((kind, String(entry, "code")), entry))
                    throw new InvalidDataException("Registry definition is ambiguous: duplicate code.");
        var identities = entries.Keys.Where(x => x.Kind == "constellation").Select(x => x.Code).ToHashSet();
        if (!identities.SetEquals(ConstellationRegistry.RecognisedCodes) || registry.GetProperty("schemaVersion").GetString() != "1.0.0")
            throw new InvalidDataException("Registry identities/version differ from generated registry.");

        // Resolve every available definition at startup, including disabled definitions.
        foreach (var (key, entry) in entries)
        {
            bool available = key.Kind == "asterism" || entry.GetProperty("lineSets").GetArrayLength() > 0;
            if (available) Resolve(key.Kind, key.Code);
            if (Strings(entry.GetProperty("capabilities"), "scenes").Length > 0 && !available)
                throw new InvalidDataException("Registry capability requires a definition.");
        }
        Constellations = registry.GetProperty("constellations").EnumerateArray()
            .Where(e => Strings(e.GetProperty("capabilities"), "scenes").Length > 0)
            .Select(e => (ConstellationResponse)Resolve("constellation", String(e, "code"))).ToArray();
        Asterisms = registry.GetProperty("asterisms").EnumerateArray()
            .Where(e => Strings(e.GetProperty("capabilities"), "scenes").Contains("Asterism"))
            .Select(e => ResolveAsterism(String(e, "code"))).ToArray();
        Capabilities = new(String(registry, "schemaVersion"), String(registry, "registryVersion"),
            registry.GetProperty("constellations").EnumerateArray().Select(e =>
            {
                string code = String(e, "code");
                var lines = e.GetProperty("lineSets").EnumerateArray().Select(l => String(l, "id")).ToArray();
                var caps = e.GetProperty("capabilities");
                var boundary = e.GetProperty("boundary");
                return new ConstellationCapability(String(e, "iau"), code, String(e, "latin"), Names(e),
                    new(lines.Length > 0, lines), new(boundary.GetProperty("available").GetBoolean(),
                        boundary.GetProperty("datasetRef").GetString()), new(Strings(caps, "scenes")), Strings(caps, "projections"),
                    registry.GetProperty("asterisms").EnumerateArray().Where(a => Strings(a, "parentConstellations").Contains(code))
                        .Select(a => String(a, "code")).ToArray());
            }).ToArray(), registry.GetProperty("asterisms").EnumerateArray().Select(e =>
                new AsterismRegistryCapability(String(e, "code"), Names(e), Strings(e, "parentConstellations"),
                    new(Strings(e.GetProperty("capabilities"), "scenes")), Strings(e.GetProperty("capabilities"), "projections"))).ToArray());
    }

    private RegistryNames Names(JsonElement entry)
    {
        var term = terms[String(entry, "termId")];
        string international = String(term, "internationalName"), status = String(term, "status");
        return new(international, status == "approved" ? String(term, "displayName") : international, status);
    }
    private static string String(JsonElement entry, string name) => entry.GetProperty(name).GetString()
        ?? throw new InvalidDataException($"Registry {name} must be a string.");
    private static string[] Strings(JsonElement entry, string name) => entry.GetProperty(name).EnumerateArray().Select(x => x.GetString()!).ToArray();
    private static int[][] Edges(JsonElement entry) => entry.GetProperty("edges").Deserialize<int[][]>()!;

    private JsonElement Definition(string kind, string code)
    {
        if (!entries.TryGetValue((kind, code), out var entry)) throw new InvalidDataException("Registry identity is unresolved.");
        var definition = entry;
        if (kind == "constellation")
        {
            var lines = entry.GetProperty("lineSets");
            if (lines.GetArrayLength() != 1) throw new InvalidDataException("Registry definition is unresolved or ambiguous.");
            definition = lines[0];
        }
        bool reference = definition.TryGetProperty("datasetRef", out var dataset);
        bool native = definition.TryGetProperty("edges", out _);
        if (reference == native || reference && entry.TryGetProperty("stars", out _))
            throw new InvalidDataException("Registry definition is unresolved or ambiguous.");
        if (!reference) return definition;
        if (dataset.GetString() != "scene-definitions-v1.json#" + code)
            throw new InvalidDataException("Registry datasetRef must reference this code in the frozen dataset.");
        var matches = legacy.GetProperty(kind + "s").EnumerateArray().Where(e => String(e, "code") == code).ToArray();
        if (matches.Length != 1) throw new InvalidDataException("Registry datasetRef must resolve exactly once.");
        return matches[0];
    }

    public object Resolve(string kind, string code)
    {
        if (kind == "asterism")
        {
            return ResolveAsterism(code);
        }
        if (kind != "constellation") throw new InvalidDataException("Unknown registry kind.");
        var definition = Definition(kind, code);
        var entry = entries[(kind, code)];
        bool legacySource = entry.GetProperty("lineSets")[0].TryGetProperty("datasetRef", out _);
        return new ConstellationResponse(code, legacySource ? String(definition, "name") : Names(entry).International, Edges(definition));
    }

    public AsterismResponse ResolveAsterism(string code)
    {
        var definition = Definition("asterism", code);
        var entry = entries[("asterism", code)];
        bool legacySource = entry.TryGetProperty("datasetRef", out _);
        return new(code, legacySource ? String(definition, "name") : Names(entry).International,
            legacySource ? Strings(definition, "constellationCodes") : Strings(entry, "parentConstellations"),
            (legacySource ? definition.GetProperty("starHipIds") : entry.GetProperty("stars")).Deserialize<int[]>()!, Edges(definition));
    }
}

public static class ConstellationCapabilityEndpoints
{
    public static void MapConstellationCapabilities(this WebApplication app, RegistryCatalog registry) =>
        app.MapGet("/api/capabilities/constellations", () => Results.Ok(registry.Capabilities))
            .WithName("GetConstellationCapabilities").Produces<ConstellationRegistryResponse>()
            .WithDescription("All 88 recognised IAU constellations. Names use the approved Albanian term or international fallback; albanianStatus retains editorial status. Line definitions, asterisms, boundaries, scenes and projections are distinct. A code is executable only for its listed scenes. Code fields are strings; registry data additions do not change this schema.");
}
