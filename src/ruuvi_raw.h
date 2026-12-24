#ifndef RUUVI_RAW_H
#define RUUVI_RAW_H
#include "app_config.h"
struct ruuvi_raw;
typedef void (*ruuvi_raw_publish)(const char *json, bool available, void *data);
struct ruuvi_raw *ruuvi_raw_start(int adapter,const char *mac,const struct app_config *cfg,
                                 ruuvi_raw_publish publish,void *data);
/* 1: first valid target report, 0: deadline, -1: error, -2: cancellation.
 * Leaves scanning enabled. timeout_ms must be <= 20000. */
int ruuvi_raw_wait_first(struct ruuvi_raw *s,unsigned timeout_ms,int cancel_fd);
void ruuvi_raw_stop(struct ruuvi_raw *s);
#endif
