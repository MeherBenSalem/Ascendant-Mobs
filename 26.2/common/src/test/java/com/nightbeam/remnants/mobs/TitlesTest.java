package com.nightbeam.remnants.mobs;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import com.nightbeam.remnants.mobs.mob.Titles;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

class TitlesTest {
    @AfterEach
    void reset() {
        Titles.reset();
    }

    /** Titles from before datapack titles existed: existing worlds must keep getting exactly these. */
    @Test
    void builtInTitlesAreUnchanged() {
        assertEquals("Vorimund the Ashen", Titles.of(0L));
        assertEquals("Belidun the Withered", Titles.of(1L));
        assertEquals("Beloeth the Unbroken", Titles.of(99L));
        assertEquals("Ereanzar the Nightborn", Titles.of(123456789L));
    }

    @Test
    void noFilesMeansBuiltIn() {
        assertEquals(Titles.BUILT_IN, Titles.merge(Map.of(), message -> { }));
    }

    @Test
    void filesAddByDefault() {
        Titles.Lists lists = Titles.merge(Map.of("pack:extra", json("{\"epithets\": [\"the Kind\"]}")), message -> { });
        assertEquals(Titles.BUILT_IN.epithets().size() + 1, lists.epithets().size());
        assertEquals("the Kind", lists.epithets().get(lists.epithets().size() - 1));
        assertEquals(Titles.BUILT_IN.first(), lists.first());
    }

    @Test
    void replaceDropsOnlyTheListsTheFileHas() {
        Titles.Lists lists = Titles.merge(Map.of(
                "b:replace", json("{\"replace\": true, \"first\": [\"Ka\"], \"middle\": [\"\"], \"last\": [\"rn\"]}"),
                "a:add", json("{\"first\": [\"Lo\"]}")), message -> { });
        assertEquals(List.of("Lo", "Ka"), lists.first());
        assertEquals(List.of("rn"), lists.last());
        assertEquals(Titles.BUILT_IN.epithets(), lists.epithets());
        Titles.apply(lists);
        assertTrue(Titles.of(5L).matches("(Lo|Ka)rn the .+"), Titles.of(5L));
    }

    @Test
    void emptyEpithetLeavesNoTrailingSpace() {
        Titles.Lists lists = new Titles.Lists(List.of("Ka"), List.of(""), List.of("rn"), List.of(""));
        assertEquals("Karn", Titles.of(3L, lists));
    }

    @Test
    void badPartsAreSkippedWithAWarning() {
        List<String> warnings = new ArrayList<>();
        Titles.Lists lists = Titles.merge(Map.of(
                "a:bad", json("[1, 2]"),
                "b:typo", json("{\"epithet\": [\"the Lost\"], \"last\": \"rn\", \"first\": [\"Ka\", 3]}"),
                "c:empty", json("{\"replace\": true, \"epithets\": []}")), warnings::add);
        assertEquals(5, warnings.size(), warnings.toString());
        assertTrue(lists.first().contains("Ka"));
        assertFalse(lists.first().contains("3"));
        assertEquals(Titles.BUILT_IN.last(), lists.last());
        assertEquals(Titles.BUILT_IN.epithets(), lists.epithets(), "an emptied list keeps the built-in entries");
    }

    private static JsonElement json(String text) {
        return JsonParser.parseString(text);
    }
}
