#include "agent_keys.h"
#include "state.h"

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

#define KEYS_FILE "agent_keys.conf"

const AgentVendor agent_vendors[] = {
    { "mistral", "Mistral" },
};
const int agent_vendor_count = (int)(sizeof agent_vendors / sizeof agent_vendors[0]);

const char *agent_vendor_label(const char *id)
{
    for (int i = 0; i < agent_vendor_count; i++)
        if (strcmp(agent_vendors[i].id, id) == 0)
            return agent_vendors[i].label;
    return id;
}

void agent_keys_wipe(void *memory, size_t n)
{
    volatile unsigned char *p = memory;
    while (n--)
        *p++ = 0;
}

void agent_keys_clear(AgentKeys *keys)
{
    agent_keys_wipe(keys, sizeof *keys);
}

AgentKey *agent_keys_active(AgentKeys *keys)
{
    for (int i = 0; i < keys->count; i++)
        if (keys->keys[i].id == keys->active)
            return &keys->keys[i];
    return NULL;
}

/* id <tab> vendor <tab> name <tab> model <tab> secret */
static int parse_key(AgentKey *key, char *line)
{
    char *fields[5];
    for (int i = 0; i < 4; i++) {
        fields[i] = line;
        char *tab = strchr(line, '\t');
        if (!tab)
            return -1;
        *tab = '\0';
        line = tab + 1;
    }
    fields[4] = line;

    char *end;
    long id = strtol(fields[0], &end, 10);
    if (end == fields[0] || *end || id <= 0 || id > INT_MAX || !fields[1][0] || !fields[2][0] ||
        !fields[4][0] || strlen(fields[1]) >= sizeof key->vendor ||
        strlen(fields[2]) >= sizeof key->name || strlen(fields[3]) >= sizeof key->model ||
        strlen(fields[4]) >= sizeof key->secret)
        return -1;
    key->id = (int)id;
    strcpy(key->vendor, fields[1]);
    strcpy(key->name, fields[2]);
    strcpy(key->model, fields[3]);
    strcpy(key->secret, fields[4]);
    return 0;
}

/* key id <tab> model <tab> level */
static int parse_reasoning(AgentReasoning *r, char *line)
{
    char *end, *model, *level;
    long id = strtol(line, &end, 10);
    if (end == line || *end != '\t' || id <= 0 || id > INT_MAX)
        return -1;
    model = end + 1;
    level = strchr(model, '\t');
    if (!level)
        return -1;
    *level++ = '\0';
    if (!model[0] || !level[0] || strchr(level, '\t') ||
        strlen(model) >= sizeof r->model || strlen(level) >= sizeof r->level)
        return -1;
    r->key_id = (int)id;
    strcpy(r->model, model);
    strcpy(r->level, level);
    return 0;
}

int agent_keys_load(AgentKeys *keys, char *err, size_t errn)
{
    char path[PATH_MAX], line[1024];
    memset(keys, 0, sizeof *keys);
    if (state_config_path(KEYS_FILE, path, sizeof path) != 0) {
        snprintf(err, errn, "Cannot find the configuration folder");
        return -1;
    }
    FILE *f = fopen(path, "r");
    if (!f) {
        if (errno == ENOENT)
            return 0;
        snprintf(err, errn, "Cannot read %s: %s", KEYS_FILE, strerror(errno));
        return -1;
    }
    (void)!fchmod(fileno(f), 0600);         /* in case it was copied or edited */

    int number = 0, bad = 0;
    while (!bad && fgets(line, sizeof line, f)) {
        number++;
        size_t len = strlen(line);
        if (len && line[len - 1] == '\n')
            line[--len] = '\0';
        else if (!feof(f))
            bad = 1;                        /* too long for any valid line */
        if (len && line[len - 1] == '\r')
            line[--len] = '\0';
        if (bad || !line[0] || line[0] == '#')
            continue;
        if (strncmp(line, "active\t", 7) == 0) {
            keys->active = atoi(line + 7);
        } else if (strncmp(line, "key\t", 4) == 0 && keys->count < AGENT_KEYS_MAX &&
                   parse_key(&keys->keys[keys->count], line + 4) == 0) {
            keys->count++;
        } else if (strncmp(line, "reasoning\t", 10) == 0 && keys->reasoning_count < AGENT_REASONING_MAX &&
                   parse_reasoning(&keys->reasoning[keys->reasoning_count], line + 10) == 0) {
            keys->reasoning_count++;
        } else {
            bad = 1;
        }
    }
    fclose(f);
    agent_keys_wipe(line, sizeof line);
    if (bad) {
        agent_keys_clear(keys);
        snprintf(err, errn, "%s has an invalid line %d; fix or remove it", KEYS_FILE, number);
        return -1;
    }
    return 0;
}

int agent_keys_save(const AgentKeys *keys, char *err, size_t errn)
{
    char path[PATH_MAX], temp[PATH_MAX + 32];
    if (state_config_path(KEYS_FILE, path, sizeof path) != 0) {
        snprintf(err, errn, "Cannot find the configuration folder");
        return -1;
    }
    snprintf(temp, sizeof temp, "%s.%ld.tmp", path, (long)getpid());
    unlink(temp);                           /* so O_EXCL below creates it 0600 */
    int fd = open(temp, O_WRONLY | O_CREAT | O_EXCL, 0600);
    FILE *f = fd >= 0 ? fdopen(fd, "w") : NULL;
    if (!f) {
        snprintf(err, errn, "Cannot save %s: %s", KEYS_FILE, strerror(errno));
        if (fd >= 0)
            close(fd);
        unlink(temp);
        return -1;
    }
    int failed = fprintf(f, "# Candles dataset agent API keys. Manage them in the program: d, Agent key.\n"
                            "active\t%d\n", keys->active) < 0;
    for (int i = 0; i < keys->count; i++) {
        const AgentKey *k = &keys->keys[i];
        if (fprintf(f, "key\t%d\t%s\t%s\t%s\t%s\n", k->id, k->vendor, k->name, k->model, k->secret) < 0)
            failed = 1;
    }
    for (int i = 0; i < keys->reasoning_count; i++) {
        const AgentReasoning *r = &keys->reasoning[i];
        if (fprintf(f, "reasoning\t%d\t%s\t%s\n", r->key_id, r->model, r->level) < 0)
            failed = 1;
    }
    if (fclose(f) != 0)
        failed = 1;
    if (failed || rename(temp, path) != 0) {
        snprintf(err, errn, "Cannot save %s: %s", KEYS_FILE, strerror(errno));
        unlink(temp);
        return -1;
    }
    return 0;
}

/* Copies s without surrounding blanks, and refuses what would break the file. */
static int clean_field(char *out, size_t n, const char *s)
{
    while (isspace((unsigned char)*s))
        s++;
    size_t len = strlen(s);
    while (len && isspace((unsigned char)s[len - 1]))
        len--;
    if (!len || len >= n)
        return -1;
    for (size_t i = 0; i < len; i++)
        if ((unsigned char)s[i] < 32 || s[i] == 127)
            return -1;
    memcpy(out, s, len);
    out[len] = '\0';
    return 0;
}

int agent_keys_add(AgentKeys *keys, const char *vendor, const char *name, const char *secret,
                   char *err, size_t errn)
{
    if (keys->count >= AGENT_KEYS_MAX) {
        snprintf(err, errn, "Too many keys (at most %d)", AGENT_KEYS_MAX);
        return -1;
    }
    AgentKey key;
    memset(&key, 0, sizeof key);
    if (clean_field(key.vendor, sizeof key.vendor, vendor) != 0 ||
        clean_field(key.name, sizeof key.name, name) != 0) {
        snprintf(err, errn, "The key needs a name of at most %d characters", (int)sizeof key.name - 1);
        return -1;
    }
    if (clean_field(key.secret, sizeof key.secret, secret) != 0) {
        snprintf(err, errn, "That does not look like an API key");
        return -1;
    }
    int id = 1;
    for (int i = 0; i < keys->count; i++) {
        if (strcasecmp(keys->keys[i].name, key.name) == 0) {
            snprintf(err, errn, "There is already a key named %s", keys->keys[i].name);
            agent_keys_wipe(&key, sizeof key);
            return -1;
        }
        if (keys->keys[i].id >= id)
            id = keys->keys[i].id + 1;
    }
    key.id = id;
    keys->keys[keys->count++] = key;
    keys->active = id;
    agent_keys_wipe(&key, sizeof key);
    return 0;
}

void agent_keys_remove(AgentKeys *keys, int index)
{
    if (index < 0 || index >= keys->count)
        return;
    if (keys->keys[index].id == keys->active)
        keys->active = 0;
    for (int i = keys->reasoning_count - 1; i >= 0; i--)
        if (keys->reasoning[i].key_id == keys->keys[index].id) {
            keys->reasoning[i] = keys->reasoning[--keys->reasoning_count];
            memset(&keys->reasoning[keys->reasoning_count], 0, sizeof keys->reasoning[0]);
        }
    memmove(&keys->keys[index], &keys->keys[index + 1],
            (size_t)(keys->count - index - 1) * sizeof keys->keys[0]);
    keys->count--;
    agent_keys_wipe(&keys->keys[keys->count], sizeof keys->keys[0]);
}

int agent_key_set_model(AgentKey *key, const char *model, char *err, size_t errn)
{
    char clean[sizeof key->model];
    if (clean_field(clean, sizeof clean, model) != 0) {
        snprintf(err, errn, "That model's name cannot be kept");
        return -1;
    }
    strcpy(key->model, clean);
    return 0;
}

static int reasoning_index(const AgentKeys *keys, const AgentKey *key)
{
    for (int i = 0; i < keys->reasoning_count; i++)
        if (keys->reasoning[i].key_id == key->id && strcmp(keys->reasoning[i].model, key->model) == 0)
            return i;
    return -1;
}

const char *agent_key_reasoning(const AgentKeys *keys, const AgentKey *key)
{
    int i = reasoning_index(keys, key);
    return i >= 0 ? keys->reasoning[i].level : "";
}

int agent_key_set_reasoning(AgentKeys *keys, const AgentKey *key, const char *level,
                            char *err, size_t errn)
{
    int i = reasoning_index(keys, key);
    if (!level[0]) {
        if (i >= 0) {
            keys->reasoning[i] = keys->reasoning[--keys->reasoning_count];
            memset(&keys->reasoning[keys->reasoning_count], 0, sizeof keys->reasoning[0]);
        }
        return 0;
    }
    if (!key->model[0] || strlen(level) >= sizeof keys->reasoning[0].level) {
        snprintf(err, errn, "That reasoning level cannot be kept");
        return -1;
    }
    if (i < 0) {
        if (keys->reasoning_count >= AGENT_REASONING_MAX) {
            snprintf(err, errn, "Too many remembered reasoning levels");
            return -1;
        }
        i = keys->reasoning_count++;
        keys->reasoning[i].key_id = key->id;
        strcpy(keys->reasoning[i].model, key->model);
    }
    strcpy(keys->reasoning[i].level, level);
    return 0;
}
