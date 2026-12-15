package webui.stats.mc.compat;

import net.minecraft.advancements.AdvancementType;
import net.minecraft.advancements.DisplayInfo;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ItemStackTemplate;

public final class DisplayCompat {
	private DisplayCompat() {
	}

	public static Component title(DisplayInfo info) {
		return info.getTitle();
	}

	public static Component description(DisplayInfo info) {
		return info.getDescription();
	}

	public static ItemStackTemplate icon(DisplayInfo info) {
		return info.getIcon();
	}

	public static AdvancementType type(DisplayInfo info) {
		return info.getType();
	}

	public static boolean hidden(DisplayInfo info) {
		return info.isHidden();
	}
}
