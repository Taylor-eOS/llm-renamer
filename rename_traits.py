import sys
from gguf_llm_library import ask_llm

INPUT_FILE = "export_vnvs_utf8.txt"
OUTPUT_FILE = "export_vnvs_utf8_output.txt"
STOP_MARKER = "hidden trait dummy"
state = {
    "epithet_count": 0,
    "epithet_v_count": 0,
    "raw_lines": [],
    "output_lines": [],
    "stop_index": None
}

def find_stop_index():
    for i, line in enumerate(state["raw_lines"]):
        if STOP_MARKER in line.strip().lstrip("\ufeff\xa0\xc2 ").lower():
            return i
    return len(state["raw_lines"])

def split_into_blocks(lines):
    blocks = []
    current = []
    for line in lines:
        stripped = line.strip().lstrip("\xa0\xc2 ")
        is_separator = False
        if stripped.startswith("\xac") or stripped.startswith("¬"):
            body = stripped[1:].strip()
            if body and set(body.replace(" ", "")) <= {"-"}:
                is_separator = True
        if is_separator:
            if current:
                blocks.append(current)
                current = []
            blocks.append([line])
            continue
        current.append(line)
    if current:
        blocks.append(current)
    return blocks

def parse_tagged_line(line):
    stripped = line.strip()
    if stripped.startswith("¬") or stripped.startswith("\xac"):
        return None
    if not stripped.startswith("{"):
        return None
    close = stripped.find("}")
    if close == -1:
        return None
    return stripped[1:close]
def parse_block_fields(block_lines):
    fields = {}
    order = []
    i = 0
    n = len(block_lines)
    while i < n:
        tag = parse_tagged_line(block_lines[i])
        if tag is None:
            i += 1
            continue
        value_lines = []
        j = i + 1
        while j < n and parse_tagged_line(block_lines[j]) is None:
            value_lines.append(j)
            j += 1
        fields[tag] = value_lines
        order.append(tag)
        i = j
    return fields, order

def get_base_tag(order):
    for tag in order:
        if not (tag.endswith("_desc") or tag.endswith("_effects_desc") or tag.endswith("_epithet_desc")):
            return tag
    return order[0] if order else None

def find_name_line_index(value_line_indices, block_lines):
    for idx in value_line_indices:
        if block_lines[idx].strip():
            return idx
    return None

def process_block(block_lines):
    fields, order = parse_block_fields(block_lines)
    if not order:
        state["output_lines"].extend(block_lines)
        return
    base_tag = get_base_tag(order)
    if base_tag is None:
        state["output_lines"].extend(block_lines)
        return
    desc_tag = f"{base_tag}_desc"
    effects_tag = f"{base_tag}_effects_desc"
    epithet_tag = f"{base_tag}_epithet_desc"
    if desc_tag not in fields or effects_tag not in fields:
        state["output_lines"].extend(block_lines)
        return
    if epithet_tag in fields:
        state["epithet_count"] += 1
        name_index = find_name_line_index(fields[epithet_tag], block_lines)
        if name_index is not None:
            target_line = block_lines[name_index]
            if "v" in target_line or "V" in target_line:
                state["epithet_v_count"] += 1
                original_name = target_line.strip()
                if False: context_str = "".join(block_lines).replace("\r", " ").replace("\n", " ")[:100]
                prompt = f"'{original_name}' is a Roman name from a Total War game. That may have been spelled with a v when we would use a u. Return the Roman name as it would be in the natural modern spelling which does use u. If the v is natural as it would have been spelled in modern use, then leave it. Return ONLY the corrected name string itself. The name is: '{original_name}'."
                print(prompt)
                corrected_name = ask_llm(prompt, 5).strip()
                if corrected_name:
                    line_ending = "\r\n" if target_line.endswith("\r\n") else "\n"
                    block_lines[name_index] = f"{corrected_name}{line_ending}"
                    print(f"Converted: {original_name} -> {corrected_name}")
                else:
                    print(f"Not converted: {original_name}")
    state["output_lines"].extend(block_lines)

def main():
    try:
        with open(INPUT_FILE, "r", encoding="utf-8-sig") as file_in:
            state["raw_lines"] = file_in.readlines()
        stop_index = find_stop_index()
        head_lines = state["raw_lines"][:stop_index]
        tail_lines = state["raw_lines"][stop_index:]
        blocks = split_into_blocks(head_lines)
        for block in blocks:
            is_separator_block = len(block) == 1 and (block[0].strip().lstrip("\xa0\xc2 ").startswith("¬") or block[0].strip().lstrip("\xa0\xc2 ").startswith("\xac"))
            if is_separator_block:
                state["output_lines"].extend(block)
            else:
                process_block(block)
        state["output_lines"].extend(tail_lines)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as file_out:
            for out_line in state["output_lines"]:
                file_out.write(out_line)
        print(f"Epithet descriptions found: {state['epithet_count']}")
        print(f"Epithet descriptions with v: {state['epithet_v_count']}")
    except FileNotFoundError:
        print("Error: export_vnvs_utf8.txt not found.")
        sys.exit(1)

if __name__ == "__main__":
    main()

