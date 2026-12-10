#include "grabber.h"
#include "test_support.h"
#include <fcntl.h>
#include <poll.h>

static int stream(Grabber *g,int history)
{
    int descriptors[2]; CHECK(!pipe(descriptors)); grab_init(g);
    g->fd=descriptors[0]; g->history=history;
    CHECK(fcntl(g->fd,F_SETFL,O_NONBLOCK)>=0); return descriptors[1];
}

static void send_text(int fd,const char *text)
{
    CHECK(write(fd,text,strlen(text))==(ssize_t)strlen(text));
}

static void split_history_protocol(void)
{
    Grabber g; int fd=stream(&g,1);
    send_text(fd,"RE"); CHECK(grab_poll(&g)==GRAB_IDLE);
    send_text(fd,"PLACE\r\nnoise\nROW 2026-01-02,10,11,12,9,100\r\nEND ");
    CHECK(grab_poll(&g)==GRAB_IDLE); CHECK(g.days==1 && g.replace_csv);
    send_text(fd,"1\n"); CHECK(grab_poll(&g)==GRAB_HISTORY);
    CHECK(!strcmp(g.csv,"2026-01-02,10,11,12,9,100\n"));
    CHECK(g.csv_len==strlen(g.csv));
    close(fd); CHECK(grab_poll(&g)==GRAB_ENDED); grab_stop(&g);
    CHECK(g.fd==-1 && !g.csv && g.pid==0); grab_stop(&g);
}

static void live_messages_and_errors(void)
{
    Grabber g; int fd=stream(&g,0);
    const char *states[]={"open","pre","post","closed"};
    for (int state=0;state<4;state++) {
        char line[256]; snprintf(line,sizeof line,"LIVE %s 2026-01-02 1 10 12 9 11 100\n",states[state]);
        send_text(fd,line); CHECK(grab_poll(&g)==GRAB_READING);
        CHECK(g.reading.state==(MarketState)state && g.reading.has_candle);
        CHECK(!strcmp(g.reading.date,"2026-01-02")); NEAR(g.reading.price,11,1e-14);
    }
    send_text(fd,"LIVE invalid 2026-01-02 1 10 12 9 11 100\nLIVE broken\n");
    CHECK(grab_poll(&g)==GRAB_IDLE);
    send_text(fd,"LIVE closed 2026-01-03 0 0 0 0 0 0\n");
    CHECK(grab_poll(&g)==GRAB_READING && !g.reading.has_candle);
    send_text(fd,"ERR simulated network error\n"); CHECK(grab_poll(&g)==GRAB_ERROR);
    CHECK(!strcmp(g.err,"simulated network error")); close(fd); grab_stop(&g);
}

static void dataset_messages(void)
{
    Grabber g; int fd=stream(&g,0); g.dataset=1;
    send_text(fd,"STATUS asking\nnoise\nLIVE open 2026-01-02 1 10 12 9 11 100\nROW 2026-01-02,1,1,1,1,1\nSTA");
    CHECK(grab_poll(&g)==GRAB_STATUS && !strcmp(g.status,"asking"));
    CHECK(grab_poll(&g)==GRAB_IDLE && g.days==0 && !g.reading.date[0]);
    send_text(fd,"TUS reading\nRESULT 3 rows\nDATASET /tmp/a b/x.csv\n");
    CHECK(grab_poll(&g)==GRAB_STATUS && !strcmp(g.status,"reading"));
    CHECK(grab_poll(&g)==GRAB_DATASET && !strcmp(g.dataset_path,"/tmp/a b/x.csv"));
    CHECK(!strcmp(g.dataset_note,"3 rows"));
    send_text(fd,"DESCRIPTION What it is.\nGAVE_UP nothing found\n");
    CHECK(grab_poll(&g)==GRAB_GAVE_UP && !strcmp(g.err,"nothing found"));
    CHECK(!strcmp(g.dataset_description,"What it is."));
    send_text(fd,"ITEM model-a\nITEM model-b\nITEMS_END\n");
    CHECK(grab_poll(&g)==GRAB_ITEMS && g.days==2);
    CHECK(!strcmp(g.csv,"model-a\nmodel-b\n"));
    send_text(fd,"ERR no key\n"); CHECK(grab_poll(&g)==GRAB_ERROR && !strcmp(g.err,"no key"));
    close(fd); grab_stop(&g);
}

static GrabEvent await_event(Grabber *g)
{
    for (int attempt=0;attempt<100;attempt++) {
        GrabEvent event=grab_poll(g); if (event!=GRAB_IDLE) return event;
        struct pollfd fd={.fd=grab_fd(g),.events=POLLIN}; poll(&fd,1,20);
    }
    CHECK(!"helper event timed out"); return GRAB_IDLE;
}

static void actual_dataset_child(void)
{
    test_write("dataset_agent.py","import sys\n"
        "key = sys.stdin.readline().strip()\n"
        "print('STATUS ' + ' / '.join(sys.argv[1:]) + ' key=' + key, flush=True)\n"
        "sys.stdin.read()\n");
    Settings config={0}; char error[512];
    test_path(config.dataset_agent,sizeof config.dataset_agent,"dataset_agent.py");
    snprintf(config.grabber,sizeof config.grabber,"/somewhere/else/grabber.py");
    config.agent_max_steps=264;
    const char *python=getenv("CANDLES_TEST_PYTHON");
    if (python) snprintf(config.python,sizeof config.python,"%s",python);
    AgentKey key={.id=1,.vendor="mistral",.name="my key",.model="model-a",.secret="s3cret"};
    Grabber g; grab_init(&g);
    CHECK(!grab_start_dataset(&g,&config,&key,"high","fed rates, daily",error,sizeof error));
    CHECK(await_event(&g)==GRAB_STATUS);
    CHECK(!strcmp(g.status,"build / mistral / model-a / high / my key / 264 / fed rates, daily key=s3cret"));
    grab_stop(&g); CHECK(g.fd==-1 && g.pid==0);
    CHECK(!grab_start_models(&g,&config,&key,error,sizeof error));
    CHECK(await_event(&g)==GRAB_STATUS && !strcmp(g.status,"models / mistral key=s3cret")); grab_stop(&g);
    CHECK(!grab_start_reasoning(&g,&config,&key,error,sizeof error));
    CHECK(await_event(&g)==GRAB_STATUS && !strcmp(g.status,"reasoning / mistral / model-a key=s3cret")); grab_stop(&g);
    CHECK(grab_start_dataset(&g,&config,&key,"","",error,sizeof error)==-1);
    key.model[0]=0; CHECK(grab_start_dataset(&g,&config,&key,"","x",error,sizeof error)==-1);
    /* The helper cannot start, and writing the key to it must not kill us. */
    char working[sizeof config.python]; strcpy(working,config.python);
    strcpy(config.python,"/no/such/candles-python");
    for (int i=0;i<3;i++) {
        CHECK(!grab_start_models(&g,&config,&key,error,sizeof error));
        CHECK(await_event(&g)==GRAB_ERROR && strstr(g.err,"cannot run")); grab_stop(&g);
    }
    strcpy(config.python,working);
    config.dataset_agent[0]=0; CHECK(grab_start_models(&g,&config,&key,error,sizeof error)==-1);
}

static void actual_child_lifecycle(void)
{
    test_write("helper with spaces.py","import sys\n"
        "assert sys.argv[2] == 'TEST WITH SPACES'\n"
        "if sys.argv[1] == 'history':\n"
        "    assert sys.argv[3] == '2026-01-01'\n"
        "    print('END 0', flush=True)\n"
        "else:\n"
        "    print('LIVE pre 2026-01-02 0 0 0 0 0 0', flush=True)\n"
        "sys.stdin.read()\n");
    Settings config={0}; char error[512];
    test_path(config.grabber,sizeof config.grabber,"helper with spaces.py");
    const char *python=getenv("CANDLES_TEST_PYTHON");
    if (python) snprintf(config.python,sizeof config.python,"%s",python);
    Grabber g; grab_init(&g);
    CHECK(!grab_start_history(&g,&config,"TEST WITH SPACES","2026-01-01",error,sizeof error));
    CHECK(await_event(&g)==GRAB_HISTORY && g.days==0 && !g.replace_csv); grab_stop(&g);
    CHECK(!grab_start_live(&g,&config,"TEST WITH SPACES",error,sizeof error));
    CHECK(await_event(&g)==GRAB_READING && g.reading.state==MARKET_PRE); grab_stop(&g);
    strcpy(config.python,"/no/such/candles-python");
    CHECK(!grab_start_live(&g,&config,"TEST",error,sizeof error));
    CHECK(await_event(&g)==GRAB_ERROR && strstr(g.err,"cannot run")); grab_stop(&g);
    CHECK(grab_start_live(&g,&config,"",error,sizeof error)==-1);
    config.grabber[0]=0; CHECK(grab_start_live(&g,&config,"TEST",error,sizeof error)==-1);
}

int main(void)
{
    test_setup(); RUN(split_history_protocol); RUN(live_messages_and_errors);
    RUN(dataset_messages); RUN(actual_child_lifecycle); RUN(actual_dataset_child); return test_done("Helper protocol and process lifecycle");
}
