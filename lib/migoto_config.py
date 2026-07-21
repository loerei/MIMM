import os
import re
from collections import OrderedDict

class MigotoConfigManager:
    def __init__(self, root_namespace="MIMM"):
        self.root_namespace = root_namespace

    def ensure_foreground_check_disabled(self, game, xxmi_path, game_data):
        """Patch d3dx.ini in the game root to set check_foreground_window = 0.
        
        MIMM relies on sending virtual keypresses to 3DMigoto while the game
        window is in the background. The default check_foreground_window = 1
        causes 3DMigoto to ignore those keypresses entirely.
        """
        if game not in game_data:
            return
        game_root = os.path.join(xxmi_path, game_data[game]["folder"])
        d3dx_path = os.path.join(game_root, "d3dx.ini")
        if not os.path.isfile(d3dx_path):
            return
        try:
            with open(d3dx_path, 'r', encoding='utf-8') as f:
                content = f.read()
            new_content, count = re.subn(
                r'(check_foreground_window\s*=\s*)1',
                r'\g<1>0',
                content
            )
            if count > 0:
                with open(d3dx_path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                print(f"d3dx.ini patched: check_foreground_window set to 0 for {game}")
        except Exception as e:
            print(f"Warning: Could not patch d3dx.ini for {game}: {e}")

    def setup_global_structure(self, management_path):
        if not management_path:
            return
        os.makedirs(management_path, exist_ok=True)
        global_config_path = os.path.join(management_path, "MIMM_Global.ini")
        if not os.path.exists(global_config_path):
            content = (
                f"; MIMM Global Config\n"
                f"namespace = {self.root_namespace}\\profile_manager\n\n"
                "[Constants]\n"
                "persist global $active_profile_id = 0\n"
                "persist global $mimm_cooldown = 0\n\n"
                "[KeyProfile]\n"
                "key = VK_CLEAR VK_SPACE\n"
                "run = CommandListProfile\n\n"
                "[CommandListProfile]\n"
                "$active_profile_id = cursor_screen_y\n"
            )
            with open(global_config_path, "w") as f:
                f.write(content)

    def repair_global_ini(self, management_path):
        if not management_path:
            return
        os.makedirs(management_path, exist_ok=True)
        global_config_path = os.path.join(management_path, "MIMM_Global.ini")
        correct_content = (
            f"; MIMM Global Config\n"
            f"namespace = {self.root_namespace}\\profile_manager\n\n"
            "[Constants]\n"
            "persist global $active_profile_id = 0\n"
            "persist global $mimm_cooldown = 0\n\n"
            "[KeyProfile]\n"
            "key = VK_CLEAR VK_SPACE\n"
            "run = CommandListProfile\n\n"
            "[CommandListProfile]\n"
            "$active_profile_id = cursor_screen_y\n"
        )

        needs_rewrite = False
        if not os.path.exists(global_config_path):
            print(f"MIMM_Global.ini no existe. Creando...")
            needs_rewrite = True
        else:
            try:
                with open(global_config_path, 'r') as f:
                    current_content = f.read()
                if "$mimm_cooldown" not in current_content or \
                   "$active_profile_id" not in current_content or \
                   "[KeyProfile]" not in current_content:
                    print(f"MIMM_Global.ini está desactualizado. Reescribiendo...")
                    needs_rewrite = True
            except Exception as e:
                print(f"No se pudo leer MIMM_Global.ini. Forzando reescritura. Error: {e}")
                needs_rewrite = True

        if needs_rewrite:
            try:
                with open(global_config_path, "w") as f:
                    f.write(correct_content)
                print(f"Se ha reparado MIMM_Global.ini con éxito.")
            except Exception as e:
                print(f"FATAL: No se pudo escribir el MIMM_Global.ini reparado. Error: {e}")

    def rewrite_profile_ini(self, management_path, profile_name, profile_data):
        try:
            folder_name = profile_data['folder_name']
            profile_id = profile_data['profile_id']
            ini_path = os.path.join(management_path, folder_name, "MIMM_Profile.ini")
            os.makedirs(os.path.dirname(ini_path), exist_ok=True)
            total_slots = len(profile_data.get("mods", []))
            
            active_slot = 0
            active_mod_path = profile_data.get("active_mod")
            if active_mod_path:
                for m in profile_data.get("mods", []):
                    if m.get("path") == active_mod_path:
                        active_slot = m.get("slot_id", 0)
                        break
                        
            ini_content = (
                f"; MIMM Config for: {profile_name}\n"
                f"namespace = {self.root_namespace}\\{folder_name}\n\n"
                "[Constants]\n"
                f"persist global $active_slot = {active_slot}\n"
                f"global $profile_id = {profile_id}\n"
                "persist global $saved_slot = -1\n"
                f"global $total_slots = {total_slots}\n\n"
                "[KeyMod]\n"
                f"condition = $profile_id == $\\{self.root_namespace}\\profile_manager\\active_profile_id\n"
                "key = VK_CLEAR VK_RETURN\n"
                "run = CommandListMod\n\n"
                "[CommandListMod]\n"
                "$active_slot = cursor_screen_x\n"
            )
            mod_switching_block = (
                f"\n[CommandListModNext]\n"
                f"if time > $\\{self.root_namespace}\\profile_manager\\mimm_cooldown && $active == 1\n"
                f"    if $\\{self.root_namespace}\\{folder_name}\\active_slot == $\\{self.root_namespace}\\{folder_name}\\total_slots\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = 0\n"
                f"    else\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = $\\{self.root_namespace}\\{folder_name}\\active_slot + 1\n"
                f"    endif\n"
                f"    $\\{self.root_namespace}\\profile_manager\\mimm_cooldown = time + 0.3\n"
                f"endif\n\n"
                f"[KeyModNext]\n"
                f"condition = $\\{self.root_namespace}\\profile_manager\\active_profile_id == {profile_id}\n"
                f"key = no_ctrl no_shift alt e\n"
                f"key = XB_LEFT_SHOULDER XB_RIGHT_THUMB\n"
                f"type = press\n"
                f"run = CommandListModNext\n\n"
                f"[CommandListModPrev]\n"
                f"if time > $\\{self.root_namespace}\\profile_manager\\mimm_cooldown && $active == 1\n"
                f"    if $\\{self.root_namespace}\\{folder_name}\\active_slot == 0\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = $\\{self.root_namespace}\\{folder_name}\\total_slots\n"
                f"    else\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = $\\{self.root_namespace}\\{folder_name}\\active_slot - 1\n"
                f"    endif\n"
                f"    $\\{self.root_namespace}\\profile_manager\\mimm_cooldown = time + 0.3\n"
                f"endif\n\n"
                f"[KeyModPrev]\n"
                f"condition = $\\{self.root_namespace}\\profile_manager\\active_profile_id == {profile_id}\n"
                f"key = no_ctrl no_shift alt q\n"
                f"key = XB_LEFT_SHOULDER XB_LEFT_THUMB\n"
                f"type = press\n"
                f"run = CommandListModPrev\n"
            )
            
            toggle_slot_block = (
                f"\n[KeyModToggleSlot]\n"
                f"condition = $\\{self.root_namespace}\\profile_manager\\active_profile_id == {profile_id}\n"
                f"key = no_ctrl no_shift alt w\n"
                f"key = XB_LEFT_THUMB XB_RIGHT_THUMB\n"
                f"type = press\n"
                f"run = CommandListToggleSlot\n\n"
                f"[CommandListToggleSlot]\n"
                f"if $\\{self.root_namespace}\\{folder_name}\\saved_slot == -1\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\saved_slot = $\\{self.root_namespace}\\{folder_name}\\active_slot\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\active_slot = 0\n"
                f"else\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\active_slot = $\\{self.root_namespace}\\{folder_name}\\saved_slot\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\saved_slot = -1\n"
                f"endif\n"
            )
            final_ini_content = ini_content + mod_switching_block + toggle_slot_block
            with open(ini_path, "w") as f:
                f.write(final_ini_content)
            
            print(f"Archivo .ini para '{profile_name}' actualizado con {total_slots} slots.")
            return True
        except Exception as e:
            print(f"ERROR: No se pudo reescribir el .ini del perfil para '{profile_name}': {e}")
            return False

    def rewrite_ini_file(self, ini_path, slot_id, character_folder_name, mod_folder_name, profiles_game_cat_data):
        profile_id = None
        try:
            profile_data = next(
                (p for p in profiles_game_cat_data.values() if p.get('folder_name') == character_folder_name),
                None
            )
            if profile_data:
                profile_id = profile_data.get('profile_id')
        except (KeyError, AttributeError, TypeError):
            pass

        try:
            with open(ini_path, 'r', encoding='utf-8', errors='ignore') as f:
                original_lines = f.readlines()
        except FileNotFoundError:
            return

        cleaned_lines = []
        for line in original_lines:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith(';'):
                comment_content = stripped[1:].strip()
                if not comment_content:
                    continue
            cleaned_lines.append(line)
        
        sections = OrderedDict()
        current_section = 'global'
        sections[current_section] = []
        
        profile_info_sections = ['[CommandListProfileInfo]', '[KeyShowProfile]', '[ResourceProfileInfo]']

        for line in cleaned_lines:
            stripped_line = line.strip()
            if stripped_line.startswith('[') and stripped_line.endswith(']'):
                if stripped_line in profile_info_sections:
                    current_section = None 
                else:
                    current_section = stripped_line
                    if current_section not in sections:
                        sections[current_section] = []
            elif current_section:
                sections[current_section].append(line)
                
        full_content_str = "".join(original_lines)
        is_master_ini = any('master' in k.lower() for k in sections.keys()) or \
                        any('merged mods' in l.lower() for l in sections.get('global', []))

        constants_section = '[Constants]'
        if constants_section not in sections:
            sections[constants_section] = []
            if 'global' in sections:
                sections.move_to_end(constants_section, last=False)
                sections.move_to_end('global', last=False)

        sections[constants_section] = [l for l in sections[constants_section] if '$managed_slot_id' not in l]
        sections[constants_section].insert(0, f"global $managed_slot_id = {slot_id}\n")
        
        if '$mod_enabled' not in full_content_str:
            sections[constants_section].append("global persist $mod_enabled = 1\n")
        
        constants_content = "".join(sections.get(constants_section, []))
        if '$object_detected' not in constants_content:
            sections[constants_section].append("global persist $object_detected = 0\n")
            
            first_override = next((s for s in sections if s.lower().startswith(('[textureoverride', '[shaderoverride')) and any('hash' in l.lower() for l in sections[s])), None)
            if first_override:
                sections[first_override].insert(0, "$object_detected = 1\n")

            present_section_key = next((s for s in sections if s.lower() == '[present]'), None)
            if not present_section_key:
                present_section_key = '[Present]'
                sections[present_section_key] = []

            object_reset_logic_signature = f"if $managed_slot_id == $\\{self.root_namespace}\\{character_folder_name}\\active_slot"
            if object_reset_logic_signature not in "".join(sections[present_section_key]):
                reset_logic = [
                    f"\n{object_reset_logic_signature}\n",
                    "    if $object_detected\n",
                    "        post $object_detected = 0\n",
                    "    endif\n",
                    "endif\n"
                ]
                sections[present_section_key].extend(reset_logic)

        final_output = []
        condition_wrapper = f"if $managed_slot_id == $\\{self.root_namespace}\\{character_folder_name}\\active_slot"
        wrapper_if_stripped = condition_wrapper.strip()

        for section_name, section_lines in sections.items():
            if section_name.lower() == 'global':
                final_output.extend(section_lines)
                continue
            
            final_output.append(f"\n{section_name}\n")
            
            s_lower = section_name.lower()
            is_excluded = s_lower.startswith(('[constants]', '[resource'))

            if is_excluded:
                final_output.extend(section_lines)
            elif s_lower.startswith('[key'):
                repaired_lines = []
                condition_added = False
                key_condition = f"($managed_slot_id == $\\{self.root_namespace}\\{character_folder_name}\\active_slot)"
                for line in section_lines:
                    if line.strip().lower().startswith('condition =') and key_condition not in line:
                        repaired_lines.append(line.strip() + f" && {key_condition}\n")
                        condition_added = True
                    else:
                        repaired_lines.append(line)
                if not condition_added and not any(l.strip().lower().startswith('condition =') for l in repaired_lines):
                    repaired_lines.insert(0, f"condition = {key_condition[1:-1]}\n")
                final_output.extend(repaired_lines)
            else:
                current_lines = section_lines
                while True:
                    first_line_idx = next((i for i, l in enumerate(current_lines) if l.strip()), -1)
                    last_line_idx = next((i for i in range(len(current_lines) - 1, -1, -1) if current_lines[i].strip()), -1)
                    
                    if (first_line_idx != -1 and
                        current_lines[first_line_idx].strip() == wrapper_if_stripped and
                        last_line_idx != -1 and
                        current_lines[last_line_idx].strip().lower() == 'endif'):
                        
                        content = current_lines[first_line_idx + 1 : last_line_idx]
                        unindented_content = []
                        for line in content:
                            if line.startswith('    '):
                                unindented_content.append(line[4:])
                            elif line.startswith('\t'):
                                unindented_content.append(line[1:])
                            else:
                                unindented_content.append(line)
                        current_lines = unindented_content
                    else:
                        break
                
                final_output.append(f"{condition_wrapper}\n")
                for line in current_lines:
                    final_output.append(f"    {line.lstrip()}")
                final_output.append("endif\n")

        mod_content_string = "".join(final_output)
        cleaned_mod_content = mod_content_string.rstrip()
        final_string_to_write = cleaned_mod_content

        if not is_master_ini and profile_id is not None:
            profile_info_block = f"""

[CommandListProfileInfo]
if $profileinfo == 0 && $active == 1
    pre Resource\\ShaderFixes\\help.ini\\Notification = ResourceProfileInfo
    pre run = CustomShader\\ShaderFixes\\help.ini\\FormatText
    pre $\\ShaderFixes\\help.ini\\notification_timeout = time + 2.0
    $\\{self.root_namespace}\\profile_manager\\active_profile_id = {profile_id}
    $profileinfo = 1
endif

[KeyShowProfile]
condition = $mod_enabled && ($managed_slot_id == $\\{self.root_namespace}\\{character_folder_name}\\active_slot) && $object_detected
key = no_ctrl alt shift w
key = XB_LEFT_THUMB XB_B
type = press
$profileinfo = 0
run = CommandListProfileInfo

[ResourceProfileInfo]
type = Buffer
data = "MIMM - {character_folder_name}"
"""
            final_string_to_write += profile_info_block

        with open(ini_path, 'w', encoding='utf-8', errors='ignore') as f:
            f.write(final_string_to_write.lstrip())
