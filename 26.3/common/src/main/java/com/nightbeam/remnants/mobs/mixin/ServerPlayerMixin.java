package com.nightbeam.remnants.mobs.mixin;

import com.mojang.datafixers.util.Either;
import com.nightbeam.remnants.mobs.event.HuntersMoon;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Unit;
import net.minecraft.world.attribute.BedRule;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.block.AbstractBedBlock;
import net.minecraft.world.level.block.HorizontalDirectionalBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.storage.LevelData;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Beds under a Hunter's Moon with hunters_moon.prevent_sleep on: they set the spawn point, but nobody falls asleep. */
@Mixin(ServerPlayer.class)
public abstract class ServerPlayerMixin {
    @Shadow
    protected abstract boolean bedInRange(BlockPos pos, Direction direction);

    @Shadow
    protected abstract boolean bedBlocked(BlockPos pos, Direction direction);

    @Inject(method = "startSleepInBed", at = @At("HEAD"), cancellable = true)
    private void remnants$moonKeepsAwake(AbstractBedBlock bedBlock, BlockState bedBlockState, BedRule rule, BlockPos pos, CallbackInfoReturnable<Either<Player.BedSleepingProblem, Unit>> cir) {
        ServerPlayer self = (ServerPlayer) (Object) this;
        if (self.isSleeping() || !self.isAlive() || !(self.level() instanceof ServerLevel level) || !HuntersMoon.keepsAwake(self, level)) {
            return;
        }
        BlockState state = bedBlockState;
        if (state.hasProperty(HorizontalDirectionalBlock.FACING)) {
            // The game's own checks and spawn point come first: a bed too far away or covered still says so.
            Direction direction = state.getValue(HorizontalDirectionalBlock.FACING);
            if (!bedInRange(pos, direction) || bedBlocked(pos, direction)) {
                return;
            }
            if (rule.canSetSpawn(level)) {
                self.setRespawnPosition(new ServerPlayer.RespawnConfig(new LevelData.RespawnData(GlobalPos.of(level.dimension(), pos),
                        self.getYRot(), self.getXRot()), false), true);
            }
        }
        HuntersMoon.tellAwake(self);
        cir.setReturnValue(Either.left(Player.BedSleepingProblem.OTHER_PROBLEM));
    }
}
