package com.nightbeam.remnants.mobs.mob;

import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import com.nightbeam.remnants.mobs.RemnantMobs;
import java.io.Reader;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.packs.resources.ResourceManager;

/**
 * Reads Remnant title lists from datapacks: {@code data/<namespace>/remnant_titles/*.json}.
 *
 * <p>The server's resource manager is replaced on every {@code /reload} (and datapack change), so the files are read
 * again whenever it differs from the one they were last read from. This needs no loader hook, so Fabric and
 * NeoForge/Forge behave the same. Server thread only.
 */
public final class TitleData {
    public static final String DIRECTORY = "remnant_titles";

    private static ResourceManager loadedFrom; // null until the first read

    private TitleData() {
    }

    /** Reads the files if the server's datapacks changed since the last read; otherwise does nothing. */
    public static void refresh(MinecraftServer server) {
        ResourceManager manager = server.getResourceManager();
        if (manager == loadedFrom) {
            return;
        }
        loadedFrom = manager;
        Map<String, JsonElement> files = new TreeMap<>();
        for (var entry : manager.listResources(DIRECTORY, id -> id.getPath().endsWith(".json")).entrySet()) {
            try (Reader reader = entry.getValue().openAsReader()) {
                files.put(entry.getKey().toString(), JsonParser.parseReader(reader));
            } catch (Exception e) {
                RemnantMobs.LOG.warn("Remnant titles: could not read {}: {}", entry.getKey(), e.toString());
            }
        }
        if (files.isEmpty()) {
            Titles.reset();
            return;
        }
        Titles.Lists lists = Titles.merge(files, message -> RemnantMobs.LOG.warn("Remnant titles: {}", message));
        Titles.apply(lists);
        RemnantMobs.LOG.info("Remnant titles: {} datapack file(s), {} first, {} middle, {} last, {} epithets",
                files.size(), lists.first().size(), lists.middle().size(), lists.last().size(), lists.epithets().size());
    }

    /** Forgets the datapack lists when the server stops, so the next world starts from its own datapacks. */
    public static void clear() {
        loadedFrom = null;
        Titles.reset();
    }
}
