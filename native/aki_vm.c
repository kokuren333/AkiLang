/* AKI1 Tape virtual machine. No external dependencies or source parser. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

enum { RECORD_SIZE = 17, HEADER_SIZE = 8, TAPE_SIZE = 30000 };
#define MAX_RECORDS UINT32_C(1048576)
#define DEFAULT_STEPS UINT32_C(1000000)
#define MAX_STEPS UINT32_C(10000000)

enum opcode {
    RIGHT = 1, LEFT, INC, DEC, OUTPUT, INPUT, OPEN_LOOP, CLOSE_LOOP
};

struct instruction {
    uint32_t target, line, col;
    unsigned char op;
};

static uint32_t u32le(const unsigned char *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int malformed(const char *path, const char *reason)
{
    fprintf(stderr, "error: %s: %s\n", path, reason);
    return 2;
}

/* A validated image has exactly one interpretation, even with hostile input. */
static int load(FILE *f, struct instruction **out, uint32_t *len, const char *path)
{
    unsigned char header[HEADER_SIZE], rec[RECORD_SIZE];
    struct instruction *code = NULL;
    uint32_t *stack = NULL;
    uint32_t n, pc, depth = 0;
    const char *bad = "invalid AKI1 header";

    if (fread(header, 1, sizeof header, f) != sizeof header || memcmp(header, "AKI1", 4))
        goto fail;
    n = u32le(header + 4);
    bad = "instruction count exceeds limit";
    if (n > MAX_RECORDS ||
        (n && (SIZE_MAX / n < sizeof *code || SIZE_MAX / n < sizeof *stack)))
        goto fail;
    if (n) {
        bad = "allocation failed";
        code = malloc((size_t)n * sizeof *code);
        stack = malloc((size_t)n * sizeof *stack);
        if (!code || !stack)
            goto fail;
    }
    for (pc = 0; pc < n; ++pc) {
        struct instruction *ins = code + pc;

        bad = "truncated instruction record";
        if (fread(rec, 1, sizeof rec, f) != sizeof rec)
            goto fail;
        ins->op = rec[0];
        ins->target = u32le(rec + 1);
        ins->line = u32le(rec + 5);
        ins->col = u32le(rec + 9);
        bad = "invalid opcode, source position, or reserved field";
        if (ins->op < RIGHT || ins->op > CLOSE_LOOP ||
            !ins->line || !ins->col || u32le(rec + 13))
            goto fail;
        bad = "invalid loop nesting or target";
        if (ins->op == OPEN_LOOP) {
            if (ins->target <= pc + 1 || ins->target > n)
                goto fail;
            stack[depth++] = pc;
        } else if (ins->op == CLOSE_LOOP) {
            uint32_t opening;
            if (!depth)
                goto fail;
            opening = stack[--depth];
            if (ins->target != opening + 1 || code[opening].target != pc + 1)
                goto fail;
        } else if (ins->target != UINT32_MAX) {
            bad = "unexpected target on non-loop instruction";
            goto fail;
        }
    }
    bad = "unclosed loop";
    if (depth)
        goto fail;
    bad = "trailing byte or read failure";
    if (fgetc(f) != EOF || ferror(f))
        goto fail;
    free(stack);
    *out = code;
    *len = n;
    return 0;

fail:
    free(stack);
    free(code);
    return malformed(path, bad);
}

static int runtime_error(const char *file, const struct instruction *ins,
                         const char *message)
{
    fprintf(stderr, "error: %s:%" PRIu32 ":%" PRIu32 ": %s\n",
            file, ins->line, ins->col, message);
    return 3;
}

static int run(const struct instruction *code, uint32_t n, uint32_t fuel,
               const char *path)
{
    uint8_t tape[TAPE_SIZE] = {0};
    uint32_t pc = 0, ptr = 0, steps = 0;
    while (pc < n) {
        const struct instruction *ins = code + pc;
        if (steps == fuel) {
            char reason[100];
            snprintf(reason, sizeof reason, "実行上限 %" PRIu32 " 命令に到達", fuel);
            return runtime_error(path, ins, reason);
        }
        ++steps;
        ++pc;
        switch (ins->op) {
        case RIGHT:
            if (ptr == TAPE_SIZE - 1)
                return runtime_error(path, ins, "テープ右端を超えました");
            ++ptr;
            break;
        case LEFT:
            if (ptr == 0)
                return runtime_error(path, ins, "テープ左端を超えました");
            --ptr;
            break;
        case INC:
            ++tape[ptr];
            break;
        case DEC:
            --tape[ptr];
            break;
        case OUTPUT:
            if (fputc(tape[ptr], stdout) == EOF || fflush(stdout) == EOF)
                return runtime_error(path, ins, "出力に失敗しました");
            break;
        case INPUT: {
            const int ch = fgetc(stdin);
            if (ch == EOF && ferror(stdin))
                return runtime_error(path, ins, "入力に失敗しました");
            tape[ptr] = ch == EOF ? 0 : (uint8_t)ch;
            break;
        }
        case OPEN_LOOP:
            if (tape[ptr] == 0)
                pc = ins->target;
            break;
        case CLOSE_LOOP:
            if (tape[ptr] != 0)
                pc = ins->target;
            break;
        }
    }
    return 0;
}

static int parse_limit(const char *s, uint32_t *out)
{
    uint32_t n = 0;
    if (*s == '+')
        ++s;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9')
            return 0;
        n = n * 10 + (uint32_t)(*s - '0');
        if (n > MAX_STEPS)
            return 0;
    }
    if (!n)
        return 0;
    *out = n;
    return 1;
}

int main(int argc, char **argv)
{
    uint32_t fuel = DEFAULT_STEPS, len = 0;
    int i, rc, seen_limit = 0, options = 1;
    const char *path = NULL;
    struct instruction *code = NULL;
    FILE *f;

    for (i = 1; i < argc; ++i) {
        if (options && !strcmp(argv[i], "--help")) {
            puts("usage: aki-vm [--max-steps N] BYTECODE");
            return 0;
        } else if (options && !strcmp(argv[i], "--max-steps")) {
            if (seen_limit++ || ++i == argc || !parse_limit(argv[i], &fuel))
                return malformed("aki-vm", "--max-steps must be 1..10000000");
        } else if (options && !strcmp(argv[i], "--")) {
            options = 0;
        } else if (path || (options && argv[i][0] == '-')) {
            return malformed("aki-vm", "usage: aki-vm [--max-steps N] BYTECODE");
        } else {
            path = argv[i];
        }
    }
    if (!path)
        return malformed("aki-vm", "usage: aki-vm [--max-steps N] BYTECODE");
    f = fopen(path, "rb");
    if (!f) {
        perror(path);
        return 2;
    }
    rc = load(f, &code, &len, path);
    fclose(f);
    if (rc)
        return rc;
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) == -1 ||
        _setmode(_fileno(stdout), _O_BINARY) == -1) {
        free(code);
        return malformed(path, "cannot set binary stdin/stdout");
    }
#endif
    rc = run(code, len, fuel, path);
    free(code);
    return rc;
}
