#include "agent_keys.h"
#include "state.h"
#include "test_support.h"

static void settings_validation(void)
{
    Settings s; settings_load(&s);
    CHECK(s.volume_ma_len==20 && s.bb_len==20 && s.rsi_len==3);
    NEAR(s.bb_std,2,1e-14);
    test_write(".config/candles/settings.conf","# keep this comment\nvolume_ma_len = 7\n"
        "bb_len = -1\nbb_std = nan\nrsi_len = 0\nrsi_upper = 101\n"
        "python = /path with spaces/python3\ndataset_agent = /other place/agent.py\nagent_max_steps = 500\nup = #1234AB\n"
        "swing_volume_base = inf\nswing_rsi_weight = .5\n");
    settings_load(&s);
    CHECK(s.volume_ma_len==7 && s.bb_len==20 && s.rsi_len==3);
    NEAR(s.bb_std,2,1e-14); NEAR(s.rsi_upper,97,1e-14);
    NEAR(s.swing_volume_base,.2,1e-14); NEAR(s.swing_rsi_weight,.5,1e-14);
    CHECK(!strcmp(s.python,"/path with spaces/python3"));
    CHECK(!strcmp(s.dataset_agent,"/other place/agent.py"));
    CHECK(s.agent_max_steps==500);
    CHECK(s.up.r==0x12 && s.up.g==0x34 && s.up.b==0xab);
    settings_load(&s);
    char *text=test_read(".config/candles/settings.conf");
    char *first=strstr(text,"swing_close_body_tolerance = 0.3"); CHECK(first!=NULL);
    CHECK(strstr(first+1,"swing_close_body_tolerance = 0.3")==NULL); free(text);
}

static void persistence_is_independent(void)
{
    char value[8192]; state_save_folder("/a folder/with spaces"); state_save_stock("BRK-B");
    CHECK(state_load_folder(value,sizeof value)); CHECK(!strcmp(value,"/a folder/with spaces"));
    CHECK(state_load_stock(value,sizeof value)); CHECK(!strcmp(value,"BRK-B"));
    state_save_stock("NVDA");
    char *text=test_read(".config/candles/settings.conf");
    CHECK(strstr(text,"# keep this comment") && strstr(text,"volume_ma_len = 7"));
    CHECK(!strstr(text,"stock = BRK-B")); free(text);
    View a,b,loaded; view_init(&a); view_init(&b);
    a.x_level=5; a.y_level=-4; a.x_off=17; a.y_off=12.3456789012345;
    a.show_volume=0; a.show_bb=1; a.show_rsi=1; a.period=PERIOD_MONTH;
    b.x_level=1; b.show_bb=0;
    state_save_stock_view("SPY",&a); state_save_stock_view("NVDA",&b);
    view_init(&loaded); state_load_stock_view("SPY",&loaded);
    CHECK(loaded.x_level==5 && loaded.y_level==-4 && loaded.x_off==17);
    CHECK(loaded.show_bb && loaded.show_rsi && !loaded.show_volume && loaded.period==PERIOD_MONTH);
    NEAR(loaded.y_off,a.y_off,1e-15);
    state_load_stock_view("NVDA",&loaded); CHECK(loaded.x_level==1 && !loaded.show_bb);
    View defaults; view_init(&defaults); loaded=defaults;
    state_load_stock_view("MISSING",&loaded); CHECK(!memcmp(&loaded,&defaults,sizeof loaded));
    test_write(".config/candles/views.conf","BAD = 999,0,0,0,1,0,0,0\nNAN = 1,0,0,nan,1,0,0,0\n");
    state_load_stock_view("BAD",&loaded); CHECK(!memcmp(&loaded,&defaults,sizeof loaded));
    state_load_stock_view("NAN",&loaded); CHECK(!memcmp(&loaded,&defaults,sizeof loaded));
    state_save_graph_form("15|opaque|form"); CHECK(state_load_standardize()==1);
    state_save_standardize(0); CHECK(!state_load_standardize());
    CHECK(state_load_graph_form(value,sizeof value)); CHECK(!strcmp(value,"15|opaque|form"));
    state_save_standardize(1); CHECK(state_load_standardize());
    for (int strategy=0;strategy<5;strategy++) {
        state_save_click_strategy(strategy); CHECK(state_load_click_strategy()==strategy);
    }
    state_save_click_strategy(99); CHECK(state_load_click_strategy()==4);
}

static void agent_key_registry(void)
{
    AgentKeys keys; char error[512],path[8192]; struct stat st;
    CHECK(!agent_keys_load(&keys,error,sizeof error) && keys.count==0 && !agent_keys_active(&keys));
    CHECK(!agent_keys_add(&keys,"mistral","  work key ","  secret-a\n",error,sizeof error));
    CHECK(!strcmp(keys.keys[0].name,"work key") && !strcmp(keys.keys[0].secret,"secret-a"));
    CHECK(agent_keys_active(&keys)==&keys.keys[0]);
    CHECK(!agent_keys_add(&keys,"mistral","home","secret-b",error,sizeof error));
    CHECK(agent_keys_active(&keys)==&keys.keys[1]);
    CHECK(agent_keys_add(&keys,"mistral","HOME","secret-c",error,sizeof error)==-1 && strstr(error,"already"));
    CHECK(agent_keys_add(&keys,"mistral","   ","secret-c",error,sizeof error)==-1);
    CHECK(agent_keys_add(&keys,"mistral","tab\tname","secret-c",error,sizeof error)==-1);
    CHECK(agent_keys_add(&keys,"mistral","other","tab\tsecret",error,sizeof error)==-1);
    CHECK(agent_keys_add(&keys,"mistral","other","   ",error,sizeof error)==-1);
    CHECK(keys.count==2);

    /* Each key remembers its own model, and the active key is remembered. */
    CHECK(!agent_key_set_model(&keys.keys[0],"model-a",error,sizeof error));
    CHECK(!agent_key_set_model(&keys.keys[1],"model-b",error,sizeof error));
    keys.active=keys.keys[0].id;
    CHECK(!agent_keys_save(&keys,error,sizeof error));
    test_path(path,sizeof path,".config/candles/agent_keys.conf");
    CHECK(!stat(path,&st) && (st.st_mode&0777)==0600);
    CHECK(!agent_keys_load(&keys,error,sizeof error) && keys.count==2);
    CHECK(!strcmp(agent_keys_active(&keys)->name,"work key"));
    CHECK(!strcmp(keys.keys[0].model,"model-a") && !strcmp(keys.keys[1].model,"model-b"));
    CHECK(!strcmp(keys.keys[0].secret,"secret-a") && !strcmp(keys.keys[1].secret,"secret-b"));

    /* Reasoning belongs to a key and a model together. */
    AgentKey *work=&keys.keys[0],*home=&keys.keys[1];
    CHECK(!agent_key_reasoning(&keys,work)[0]);
    CHECK(!agent_key_set_reasoning(&keys,work,"high",error,sizeof error));
    CHECK(!strcmp(agent_key_reasoning(&keys,work),"high") && !agent_key_reasoning(&keys,home)[0]);
    CHECK(!agent_key_set_reasoning(&keys,home,"low",error,sizeof error));
    CHECK(!agent_key_set_model(work,"model-c",error,sizeof error) && !agent_key_reasoning(&keys,work)[0]);
    CHECK(!agent_key_set_reasoning(&keys,work,"max",error,sizeof error));
    CHECK(!agent_key_set_model(work,"model-a",error,sizeof error) && !strcmp(agent_key_reasoning(&keys,work),"high"));
    CHECK(!agent_keys_save(&keys,error,sizeof error));
    CHECK(!agent_keys_load(&keys,error,sizeof error) && keys.reasoning_count==3);
    work=&keys.keys[0]; home=&keys.keys[1];
    CHECK(!strcmp(agent_key_reasoning(&keys,work),"high") && !strcmp(agent_key_reasoning(&keys,home),"low"));
    CHECK(!agent_key_set_reasoning(&keys,work,"high",error,sizeof error) && keys.reasoning_count==3);
    CHECK(!agent_key_set_reasoning(&keys,work,"",error,sizeof error) && !agent_key_reasoning(&keys,work)[0]);
    CHECK(keys.reasoning_count==2);
    CHECK(!agent_key_set_reasoning(&keys,work,"high",error,sizeof error) && keys.reasoning_count==3);

    /* Removing keeps ids stable; ids of existing keys are never reused. */
    int kept=keys.keys[1].id;
    agent_keys_remove(&keys,0);
    CHECK(keys.count==1 && keys.keys[0].id==kept && !agent_keys_active(&keys));
    CHECK(keys.reasoning_count==1 && keys.reasoning[0].key_id==kept);
    CHECK(!agent_keys_add(&keys,"mistral","third","secret-c",error,sizeof error));
    CHECK(keys.keys[1].id!=kept);

    /* A wrong file is an error, not an empty registry that saving would destroy,
     * and a too open one is closed. */
    CHECK(!chmod(path,0644));
    CHECK(!agent_keys_load(&keys,error,sizeof error));
    CHECK(!stat(path,&st) && (st.st_mode&0777)==0600);
    test_write(".config/candles/agent_keys.conf","active\t1\nkey\tbroken\n");
    CHECK(agent_keys_load(&keys,error,sizeof error)==-1 && strstr(error,"line 2"));
    CHECK(keys.count==0);
    agent_keys_clear(&keys); CHECK(!keys.active);
    CHECK(!unlink(path));

    CHECK(!agent_keys_load(&keys,error,sizeof error));
    for (int i=0;i<AGENT_KEYS_MAX;i++) {
        char name[32]; snprintf(name,sizeof name,"k%d",i);
        CHECK(!agent_keys_add(&keys,"mistral",name,"s",error,sizeof error));
    }
    CHECK(agent_keys_add(&keys,"mistral","full","s",error,sizeof error)==-1);
    CHECK(!strcmp(agent_vendor_label("mistral"),"Mistral") && !strcmp(agent_vendor_label("x"),"x"));
}

int main(void)
{
    test_setup(); RUN(agent_key_registry); RUN(settings_validation); RUN(persistence_is_independent);
    return test_done("Settings and per-stock persistence");
}
