package webui.stats.mc.compat;

import net.minecraft.advancements.AdvancementType;
import net.minecraft.advancements.DisplayInfo;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ItemStackTemplate;

public final class DisplayCompat {
	private DisplayCompat() {
	}

	public static Component title(DisplayInfo info) {
		return info.title();
	}

	public static Component description(DisplayInfo info) {
		return info.description();
	}

	public static ItemStackTemplate icon(DisplayInfo info) {
		return info.icon();
	}

	public static AdvancementType type(DisplayInfo info) {
		return info.type();
	}

	public static boolean hidden(DisplayInfo info) {
		return info.hidden();
	}
}
