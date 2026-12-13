from pathlib import Path
import re

ROOT = Path("src/main/java")

def replace_method(path, method_name, replacement_body):
    file = ROOT / path
    text = file.read_text(encoding="utf-8")
    # Find the method declaration, then replace its complete brace-delimited body.
    pattern = re.compile(r"\b" + re.escape(method_name) + r"\s*\([^)]*\)\s*(?:throws [^{]+)?\{")
    match = pattern.search(text)
    if not match:
        raise SystemExit(f"Could not find method {method_name} in {file}")
    open_brace = text.find("{", match.start(), match.end())
    depth = 0
    close_brace = None
    in_string = False
    in_char = False
    escaped = False
    for i in range(open_brace, len(text)):
        ch = text[i]
        if escaped:
            escaped = False
            continue
        if (in_string or in_char) and ch == chr(92):
            escaped = True
            continue
        if not in_char and ch == '"' :
            in_string = not in_string
            continue
        if not in_string and ch == "'":
            in_char = not in_char
            continue
        if in_string or in_char:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                close_brace = i
                break
    if close_brace is None:
        raise SystemExit(f"Unbalanced method body for {method_name} in {file}")
    text = text[:open_brace + 1] + "\n" + replacement_body.strip("\n") + "\n   " + text[close_brace:]
    file.write_text(text, encoding="utf-8")

# Replace every player-head material icon in the decompiled project.
for file in ROOT.rglob("*.java"):
    source = file.read_text(encoding="utf-8")
    source = source.replace("Material.PLAYER_HEAD", "Material.NAME_TAG")
    # Restore diamond inference lost by CFR for raw ArrayList constructor calls.
    source = re.sub(r"\bnew ArrayList\s*\(", "new ArrayList<>(", source)
    source = source.replace("SkullMeta", "ItemMeta")
    # These player-list classes must use ordinary item metadata, never SkullMeta.
    source = source.replace("import org.bukkit.inventory.meta.SkullMeta;\n", "")
    # CFR may emit SkullMeta declarations as well as imports; ItemMeta is the profile-free API.
    lines = source.splitlines()
    seen_imports = set()
    deduped = []
    for line in lines:
        if line.startswith("import ") and line in seen_imports:
            continue
        if line.startswith("import "):
            seen_imports.add(line)
        deduped.append(line)
    source = "\n".join(deduped) + "\n"
    file.write_text(source, encoding="utf-8")

replace_method(
    "me/otrek2002/guiadmintools/Utlis/PlayerData/PlayerDataUtils.java",
    "getCachedSkull",
    """
      if (uuid == null) {
         return new ItemStack(Material.NAME_TAG);
      }
      ItemStack cached = SKULL_CACHE.computeIfAbsent(
            uuid, key -> new ItemStack(Material.NAME_TAG));
      return cached.clone();
    """
)

replace_method(
    "me/otrek2002/guiadmintools/Items/PlayerData/PlayerSettingsItems.java",
    "skullPlayer",
    """
      ItemStack stack = s.getSkull();
      ItemMeta meta = stack.getItemMeta();
      if (meta != null) {
         String displayName = ChatColor.BOLD.toString()
               + ChatColor.GRAY + "--> " + s.getNick() + " <--";
         meta.setDisplayName(displayName);
         List<String> lore = new ArrayList<>();
         int ping = PlayerSettingsGUI.getPing(s.getNick());
         if (ping != -1) {
            lore.add(ChatColor.GRAY + "PING: " + ChatColor.GREEN + ping);
         } else {
            lore.add(ChatColor.RED + "OFFLINE");
         }
         meta.setLore(lore);
         ToolUtils.removeFlags(meta);
         stack.setItemMeta(meta);
      }
      return stack;
    """
)

replace_method(
    "me/otrek2002/guiadmintools/GUIHolders/PlayerManager/PlayerListGUI.java",
    "getSkullPlayer",
    """
      ItemStack stack = playerData.getSkull();
      ItemMeta meta = stack.getItemMeta();
      if (meta != null) {
         String displayName = ChatColor.GREEN.toString()
               + ChatColor.BOLD + playerData.getNick();
         meta.setDisplayName(displayName);
         ToolUtils.removeFlags(meta);
         stack.setItemMeta(meta);
      }
      return stack;
    """
)


replace_method(
    "me/otrek2002/guiadmintools/Utlis/PlayerData/PlayerDataStorage.java",
    "loadAll",
    """
      if (!this.database) {
         return List.of();
      }
      String sql = "SELECT uuid, nick, mute, block_movement FROM " + this.tableName + " ORDER BY updated_at, nick";
      List<StoredPlayer> players = new ArrayList<>();
      try (Connection connection = this.openConnection();
           PreparedStatement statement = connection.prepareStatement(sql);
           ResultSet result = statement.executeQuery()) {
         while (result.next()) {
            String uuidText = result.getString("uuid");
            String nick = result.getString("nick");
            try {
               UUID uuid = UUID.fromString(uuidText);
               if (nick != null && !nick.isBlank()) {
                  players.add(new StoredPlayer(nick, uuid,
                        result.getBoolean("mute"), result.getBoolean("block_movement")));
               }
            } catch (RuntimeException exception) {
               this.plugin.getLogger().warning(
                     "Skipping PlayerData database row with invalid UUID: " + uuidText);
            }
         }
      }
      return players;
    """
)


# Vineflower may reuse one local name across colon-style switch cases and
# inconsistently rename captured references. Give each online-target local
# its own name within its case segment.
setting_click = ROOT / "me/otrek2002/guiadmintools/Listeners/List/PlayerManager/PlayerSettingClick.java"
setting_source = setting_click.read_text(encoding="utf-8")
labels = list(re.finditer(r"(?m)^\s*(?:case\s+\d+\s*:|default\s*:)", setting_source))
for index, label in enumerate(labels):
    end = labels[index + 1].start() if index + 1 < len(labels) else len(setting_source)
    segment = setting_source[label.end():end]
    if re.search(r"\bPlayer\s+onlineTargetx\b", segment):
        unique_name = f"onlineTargetCase{index}"
        segment = re.sub(r"\bonlineTargetx\b|\bonlineTarget\b", unique_name, segment)
        setting_source = setting_source[:label.end()] + segment + setting_source[end:]
        # Recompute offsets after this replacement.
        labels = list(re.finditer(r"(?m)^\s*(?:case\s+\d+\s*:|default\s*:)", setting_source))
setting_click.write_text(setting_source, encoding="utf-8")

# A reassigned message string cannot be captured directly by a lambda.
ban_click = ROOT / "me/otrek2002/guiadmintools/Listeners/List/PlayerManager/PlayerBanManagerClick.java"
ban_source = ban_click.read_text(encoding="utf-8")
ban_source = ban_source.replace(
    'Main.getInst().getScheduler().runOn(target, () -> target.kickPlayer(message));',
    'String finalKickMessage = message;\n            Main.getInst().getScheduler().runOn(target, () -> target.kickPlayer(finalKickMessage));'
)
ban_click.write_text(ban_source, encoding="utf-8")

# Fail the build if a player skull/profile API remains in source.
for file in ROOT.rglob("*.java"):
    source = file.read_text(encoding="utf-8")
    forbidden = ("SkullMeta", "setOwningPlayer(", "setOwnerProfile(",
                 "setPlayerProfile(", "PlayerProfile.update(", "PlayerProfile.complete(")
    found = [token for token in forbidden if token in source]
    if found:
        raise SystemExit(f"Forbidden player profile API remains in {file}: {found}")
print("Profile-free player icon patch applied.")
