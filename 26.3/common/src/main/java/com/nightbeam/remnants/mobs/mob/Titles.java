package com.nightbeam.remnants.mobs.mob;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Consumer;

/**
 * Names for Remnant-rank mobs, picked from the mob's seed. Only the server works a title out: the mob then carries it
 * as its custom name, which Minecraft syncs to every client, so clients never need the lists.
 *
 * <p>Datapacks can add to or replace the lists with {@code data/<namespace>/remnant_titles/*.json} (read by
 * {@link TitleData}). Without such files the built-in lists below are used, so titles stay exactly as before.
 */
public final class Titles {
    private static final List<String> FIRST = List.of(
            "Vor", "Mal", "Kael", "Ash", "Dra", "Mor", "Sel", "Thar", "Uth", "Gor", "Ny", "Ves", "Il", "Kor", "Bel", "Zar",
            "Hro", "Ere", "Skal", "Oth", "Rhae", "Lur", "Grav", "Aza");
    private static final List<String> MIDDLE = List.of("", "", "a", "e", "i", "o", "u", "ae", "y", "an", "or");
    private static final List<String> LAST = List.of(
            "grim", "thas", "keth", "mir", "dun", "rok", "zar", "ion", "eth", "vex", "dra", "gar", "nos", "ul", "rith", "mund",
            "vael", "dor", "sha", "kai");
    private static final List<String> EPITHETS = List.of(
            "the Hollow", "the Unyielding", "the Ashen", "the Last", "the Pale", "the Hungering", "the Unbroken",
            "the Forsaken", "the Bloodsworn", "the Undying", "the Grave-Touched", "the Starless", "the Ruinous",
            "the Silent", "the Cinderborn", "the Oathless", "the Withered", "the Devourer", "the Nightborn", "the Remnant",
            "the Eclipsed", "the Ironbound", "the Sorrowful", "the Gloam-Eyed");

    /** The four lists a title is built from: first + middle + last, then a space and the epithet. */
    public record Lists(List<String> first, List<String> middle, List<String> last, List<String> epithets) {
        public Lists {
            first = List.copyOf(first);
            middle = List.copyOf(middle);
            last = List.copyOf(last);
            epithets = List.copyOf(epithets);
        }
    }

    /** The lists Remnants ships with. */
    public static final Lists BUILT_IN = new Lists(FIRST, MIDDLE, LAST, EPITHETS);

    /** The list keys of a remnant_titles file, in the order the parts are drawn. */
    private static final List<String> KEYS = List.of("first", "middle", "last", "epithets");
    private static final Set<String> ALLOWED = Set.of("replace", "first", "middle", "last", "epithets");

    private static volatile Lists current = BUILT_IN;

    private Titles() {
    }

    public static String of(long seed) {
        return of(seed, current);
    }

    /** Same seed maths as always: one draw each for first, middle, last and epithet, in that order. */
    public static String of(long seed, Lists lists) {
        Random random = new Random(seed ^ 0x5DEECE66DL);
        String name = pick(random, lists.first()) + pick(random, lists.middle()) + pick(random, lists.last());
        String epithet = pick(random, lists.epithets());
        return epithet.isEmpty() ? name : name + " " + epithet;
    }

    private static String pick(Random random, List<String> list) {
        return list.get(random.nextInt(list.size()));
    }

    public static Lists current() {
        return current;
    }

    public static void apply(Lists lists) {
        current = lists;
    }

    /** Back to the built-in lists (no datapack titles). */
    public static void reset() {
        current = BUILT_IN;
    }

    /**
     * Builds the lists from remnant_titles files, keyed by file id. Files are read in id order. For each list, the
     * built-in entries are kept unless a file that has that list says {@code "replace": true}; the entries of every
     * file are then added. A list that would end up empty keeps the built-in entries. Problems are passed to
     * {@code warn} and the bad part is skipped; nothing is thrown.
     */
    public static Lists merge(Map<String, JsonElement> files, Consumer<String> warn) {
        Map<String, JsonObject> valid = new TreeMap<>();
        new TreeMap<>(files).forEach((id, element) -> {
            if (element == null || !element.isJsonObject()) {
                warn.accept(id + ": not a JSON object, skipped");
                return;
            }
            JsonObject object = element.getAsJsonObject();
            for (String key : object.keySet()) {
                if (!ALLOWED.contains(key)) {
                    warn.accept(id + ": unknown key \"" + key + "\" ignored (expected replace, " + String.join(", ", KEYS) + ")");
                }
            }
            JsonElement replace = object.get("replace");
            if (replace != null && !(replace.isJsonPrimitive() && replace.getAsJsonPrimitive().isBoolean())) {
                warn.accept(id + ": \"replace\" must be true or false, read as false");
            }
            valid.put(id, object);
        });

        List<List<String>> defaults = List.of(FIRST, MIDDLE, LAST, EPITHETS);
        List<List<String>> built = new ArrayList<>();
        for (int i = 0; i < KEYS.size(); i++) {
            String key = KEYS.get(i);
            boolean replaced = false;
            List<String> added = new ArrayList<>();
            for (Map.Entry<String, JsonObject> file : valid.entrySet()) {
                JsonElement value = file.getValue().get(key);
                if (value == null) {
                    continue;
                }
                if (!value.isJsonArray()) {
                    warn.accept(file.getKey() + ": \"" + key + "\" must be a list of strings, skipped");
                    continue;
                }
                replaced |= replaces(file.getValue());
                for (JsonElement entry : value.getAsJsonArray()) {
                    if (entry.isJsonPrimitive() && entry.getAsJsonPrimitive().isString()) {
                        added.add(entry.getAsString());
                    } else {
                        warn.accept(file.getKey() + ": \"" + key + "\" entry " + entry + " is not a string, skipped");
                    }
                }
            }
            List<String> result = new ArrayList<>(replaced ? List.of() : defaults.get(i));
            result.addAll(added);
            if (result.isEmpty()) {
                warn.accept("\"" + key + "\" would be empty, the built-in list is kept");
                result.addAll(defaults.get(i));
            }
            built.add(result);
        }
        return new Lists(built.get(0), built.get(1), built.get(2), built.get(3));
    }

    private static boolean replaces(JsonObject file) {
        JsonElement replace = file.get("replace");
        return replace != null && replace.isJsonPrimitive() && replace.getAsJsonPrimitive().isBoolean() && replace.getAsBoolean();
    }
}
