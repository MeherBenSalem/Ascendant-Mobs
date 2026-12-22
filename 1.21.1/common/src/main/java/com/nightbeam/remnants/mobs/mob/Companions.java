package com.nightbeam.remnants.mobs.mob;

import com.nightbeam.remnants.mobs.config.LevelsConfig;
import com.nightbeam.remnants.mobs.config.RemnantsConfig;
import com.nightbeam.remnants.mobs.content.ModTags;
import com.nightbeam.remnants.mobs.content.Rank;
import com.nightbeam.remnants.mobs.content.Trait;
import java.util.EnumSet;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;

/**
 * Tamed animals, other owned mobs and golems that keep up with the monsters (levels.json {@code companions}, off by
 * default): they take the level monsters get where they stand, and follow it up and down. Their health keeps its share
 * of the maximum when the level changes. They never get ranks, traits or extra rewards.
 */
public final class Companions {
    /** Ticks between two looks at a companion's surroundings. */
    private static final int INTERVAL = 100;

    private Companions() {
    }

    /** Called every tick for every mob; looks again every {@link #INTERVAL} ticks, spread over the mobs. */
    public static void tick(ServerLevel level, Mob mob) {
        if ((mob.tickCount + mob.getId()) % INTERVAL == 0) {
            update(level, mob);
        }
    }

    /** Gives a companion the level of its surroundings, or takes the level away when it no longer counts as one. */
    public static void update(ServerLevel level, Mob mob) {
        LevelsConfig c = RemnantsConfig.levels();
        boolean on = c.enabled && c.companionsEnabled;
        MobData data = RemnantMob.data(mob);
        boolean following = data != null && data.flag(MobData.COMPANION);
        if (!on && !following || !mob.isAlive()) {
            return;
        }
        if (!on || !isCompanion(mob, c)) {
            if (following) {
                MobLeveler.reset(mob);
            }
            return;
        }
        if (data != null && !following && !data.flag(MobData.PASSIVE)) {
            // Leveled as something else before (a ranked monster another mod tamed, a level set by command): kept.
            return;
        }
        Integer lock = c.levelLocks.get(EntityType.getKey(mob.getType()).toString());
        int wanted = lock != null ? Math.max(0, lock) : level(Threat.at(level, mob.blockPosition(), true,
                !ModTags.is(mob.getType(), ModTags.IGNORES_DIFFICULTY)).level(), c.companionShare);
        if (following && data.level() == wanted) {
            return;
        }
        MobLeveler.set(mob, new MobData(wanted, Rank.COMMON, EnumSet.noneOf(Trait.class),
                following ? data.seed() : mob.getRandom().nextLong(), MobData.COMPANION));
    }

    /** A companion's level where monsters are level {@code monsters}. */
    public static int level(int monsters, double share) {
        return Math.max(1, (int) Math.round(monsters * share));
    }

    private static boolean isCompanion(Mob mob, LevelsConfig c) {
        EntityType<?> type = mob.getType();
        if (ModTags.is(type, ModTags.NEVER_LEVELED) || ModTags.is(type, ModTags.BOSSES) || MobFilter.matches(type, c.exclude)) {
            return false;
        }
        return MobLeveler.owned(mob) || c.companionGolems && ModTags.is(type, ModTags.COMPANIONS);
    }
}
