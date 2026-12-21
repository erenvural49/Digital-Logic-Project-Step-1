import sys
import re

# R-Type and I-Type Opcode Table (according to the order in Excel)
R_TYPES = {
    "ADD": "0000",
    "AND": "0010",
    "OR":  "0100",
    "XOR": "0110",
}

I_TYPES = {
    "ADDI": "0001",
    "ANDI": "0011",
    "ORI":  "0101",
    "XORI": "0111",
}

MEM_TYPES = {
    "LD": "1101",
    "ST": "1111",
}

# Branch n, z, p bits (PDF requirement). Not stored in the instruction word:
# the distinct branch opcode implies them; the control unit uses these values.
BRANCH_NZP = {
    "BEQ": "010",
    "BLT": "100",
    "BGT": "001",
    "BLE": "110",
    "BGE": "011",
}

# Distinct 4-bit opcode for every branch instruction (according to Excel)
BRANCH_OPCODE = {
    "BGT": "1001",
    "BEQ": "1010",
    "BGE": "1011",
    "BLT": "1100",
    "BLE": "1110",
}


def parse_reg(reg_str: str) -> str:
    reg_str = reg_str.strip().upper()
    if not re.fullmatch(r"R([0-9]|1[0-5])", reg_str):
        raise ValueError(f"Invalid register name: '{reg_str}' (must be between R0-R15)")
    reg_num = int(reg_str[1:])
    return format(reg_num, "04b")


def int_to_bin(value_str: str, bits: int, signed: bool) -> str:
    val = int(value_str.strip(), 0)  # Supports both decimal (12, -5) and hex (0x0C)
    if signed:
        min_val = -(1 << (bits - 1))
        max_val = (1 << (bits - 1)) - 1
        if not (min_val <= val <= max_val):
            raise ValueError(f"Signed value out of range: {val} ([{min_val}, {max_val}] for {bits} bits)")
        if val < 0:
            val = (1 << bits) + val
    else:
        max_val = (1 << bits) - 1
        if not (0 <= val <= max_val):
            raise ValueError(f"Unsigned value out of range: {val} ([0, {max_val}] for {bits} bits)")
    return format(val, f"0{bits}b")


def assemble_line(line: str, line_no: int) -> str:
    # Remove comments after // and leading/trailing whitespace
    code = line.split("//")[0].strip()
    if not code:
        return ""

    # Separate instruction mnemonic and arguments (comma or whitespace tolerant)
    parts = re.split(r"[\s,]+", code)
    mnemonic = parts[0].upper()
    args = parts[1:]

    if mnemonic in R_TYPES:
        if len(args) != 3:
            raise ValueError(f"Line {line_no}: {mnemonic} expects 3 arguments (DST, SRC1, SRC2)")
        binary = (
            R_TYPES[mnemonic]
            + parse_reg(args[0])
            + parse_reg(args[1])
            + parse_reg(args[2])
            + "00"  # 2-bit unused
        )

    elif mnemonic in I_TYPES:
        if len(args) != 3:
            raise ValueError(f"Line {line_no}: {mnemonic} expects 3 arguments (DST, SRC1, IMM)")
        binary = (
            I_TYPES[mnemonic]
            + parse_reg(args[0])
            + parse_reg(args[1])
            + int_to_bin(args[2], bits=6, signed=True)
        )

    elif mnemonic in MEM_TYPES:
        if len(args) != 2:
            raise ValueError(f"Line {line_no}: {mnemonic} expects 2 arguments (REG, ADDR)")
        binary = (
            MEM_TYPES[mnemonic]
            + parse_reg(args[0])
            + int_to_bin(args[1], bits=10, signed=False)
        )

    elif mnemonic == "JUMP":
        if len(args) != 1:
            raise ValueError(f"Line {line_no}: JUMP expects 1 argument (ADDR)")
        binary = "1000" + int_to_bin(args[0], bits=14, signed=True)

    elif mnemonic in BRANCH_NZP:
        if len(args) != 3:
            raise ValueError(f"Line {line_no}: {mnemonic} expects 3 arguments (OP1, OP2, ADDR)")
        binary = (
            BRANCH_OPCODE[mnemonic]
            + parse_reg(args[0])
            + parse_reg(args[1])
            + int_to_bin(args[2], bits=6, signed=True)  # 6-bit PC-relative offset
        )

    else:
        raise ValueError(f"Line {line_no}: Unknown instruction '{mnemonic}'")

    assert len(binary) == 18, f"Line {line_no}: Failed to generate 18-bit ({len(binary)} bits)"
    # 18-bit binary -> 5-digit lowercase hexadecimal (Logisim standard)
    return format(int(binary, 2), "05x")


def assemble_file(input_path: str, output_path: str):
    hex_instructions = []
    with open(input_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f, start=1):
            hex_code = assemble_line(line, idx)
            if hex_code:
                hex_instructions.append(hex_code)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("v2.0 raw\n")
        # Write at most 8 instructions per line for readability in Logisim
        for i in range(0, len(hex_instructions), 8):
            f.write(" ".join(hex_instructions[i:i + 8]) + "\n")

    print(f"Success! {len(hex_instructions)} instructions written to '{output_path}'.")


if __name__ == "__main__":
    in_file = sys.argv[1] if len(sys.argv) > 1 else "input.asm"
    out_file = sys.argv[2] if len(sys.argv) > 2 else "output.hex"
    assemble_file(in_file, out_file)