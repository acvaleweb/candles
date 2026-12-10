#ifndef AGENT_KEYS_H
#define AGENT_KEYS_H

#include <stddef.h>

/* The dataset agent's API keys, registered by the user. A key has a vendor, a
 * name chosen by the user, and its own remembered model; one key is active.
 * They live in ~/.config/candles/agent_keys.conf, not encrypted, and readable
 * only by the user. All access to that file is in agent_keys.c. */

#define AGENT_KEYS_MAX 32
#define AGENT_REASONING_MAX 256

typedef struct {
    const char *id;         /* what dataset_agent.py calls it */
    const char *label;      /* what the user sees */
} AgentVendor;

/* To add a vendor, add it here and to VENDORS in dataset_agent.py. */
extern const AgentVendor agent_vendors[];
extern const int agent_vendor_count;
const char *agent_vendor_label(const char *id);

typedef struct {
    int  id;                /* stable while the key exists */
    char vendor[32];
    char name[64];
    char model[128];        /* empty: none chosen yet */
    char secret[512];
} AgentKey;

/* The reasoning level chosen for one model of one key. A model with no entry
 * uses its default. */
typedef struct {
    int  key_id;
    char model[128];
    char level[16];
} AgentReasoning;

typedef struct {
    AgentKey keys[AGENT_KEYS_MAX];
    int count;
    int active;             /* the id of the active key; 0: none */
    AgentReasoning reasoning[AGENT_REASONING_MAX];
    int reasoning_count;
} AgentKeys;

/* A missing file is an empty registry. A file that cannot be understood is an
 * error, so that saving can never silently drop keys. Returns 0 or -1. */
int  agent_keys_load(AgentKeys *keys, char *err, size_t errn);
int  agent_keys_save(const AgentKeys *keys, char *err, size_t errn);

/* Wipes secrets from memory. Call when done with a loaded registry. */
void agent_keys_clear(AgentKeys *keys);
void agent_keys_wipe(void *memory, size_t n);

AgentKey *agent_keys_active(AgentKeys *keys);

/* Registers a key and makes it active. Blanks around the name and the secret
 * are removed. Names are unique, ignoring case. Returns 0 or -1. */
int  agent_keys_add(AgentKeys *keys, const char *vendor, const char *name, const char *secret,
                    char *err, size_t errn);

/* Removes keys->keys[index] and what it remembers. If it was active, no key is
 * active afterwards. */
void agent_keys_remove(AgentKeys *keys, int index);

/* Remembers the model for this key. Returns 0, or -1 if the name cannot be kept. */
int  agent_key_set_model(AgentKey *key, const char *model, char *err, size_t errn);

/* The level remembered for this key's current model; "" means the model's default. */
const char *agent_key_reasoning(const AgentKeys *keys, const AgentKey *key);

/* Remembers it for this key's current model; "" returns to the default. Returns 0 or -1. */
int  agent_key_set_reasoning(AgentKeys *keys, const AgentKey *key, const char *level,
                             char *err, size_t errn);

#endif
