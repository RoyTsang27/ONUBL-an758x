// SPDX-License-Identifier: GPL-2.0+
/* Test the real transfer callbacks without sockets or board I/O. */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "apps/tftp/tftp.c"
#include <lwip/memp.h>

typedef unsigned long ulong;
typedef u16_t u16;
static unsigned char ram[2048];
static int published;
static ulong length;
static struct udp_pcb pcb;
const ip_addr_t ip_addr_any = { 0 };
static ip_addr_t server = { 1 }, other = { 2 };
static sys_timeout_handler timers[4];
static unsigned char response[600];
static size_t response_length;

void *memp_malloc(memp_t pool) { abort(); }
void memp_free(memp_t pool, void *p) { abort(); }

struct udp_pcb *udp_new_ip_type(u8_t type) { return &pcb; }
void udp_remove(struct udp_pcb *p) { assert(p == &pcb); }
err_t udp_bind(struct udp_pcb *p, const ip_addr_t *ip, u16_t port) { return ERR_OK; }
void udp_recv(struct udp_pcb *p, udp_recv_fn fn, void *arg) { p->recv = fn; }
err_t udp_sendto(struct udp_pcb *p, struct pbuf *pkt, const ip_addr_t *ip, u16_t port)
{
	assert(pkt->tot_len <= sizeof(response));
	response_length = pbuf_copy_partial(pkt, response, pkt->tot_len, 0);
	return ERR_OK;
}

void sys_timeout(u32_t ms, sys_timeout_handler fn, void *arg)
{
	for (int i = 0; i < 4; i++) {
		if (!timers[i]) {
			timers[i] = fn;
			return;
		}
	}
	abort();
}

void sys_untimeout(sys_timeout_handler fn, void *arg)
{
	for (int i = 0; i < 4; i++) {
		if (timers[i] == fn) {
			timers[i] = NULL;
			return;
		}
	}
}

#define IS_ENABLED(x) 1
#define CONFIG_IS_ENABLED(x) 1
#define map_sysmem(addr, len) ((void *)(addr))
#define unmap_sysmem(p) ((void)0)
#define get_timer(t) 1
#define print_size(...) ((void)0)
#define log_err(...) ((void)0)
#define putc(c) putchar(c)
#define clamp(v,lo,hi) ((v) < (hi) ? (v) : (hi))
static int lmb_read_check(ulong addr, size_t count)
{
	assert(count && addr >= (ulong)ram);
	return addr + count > (ulong)(ram + sizeof(ram));
}

static int env_set_hex(const char *name, ulong value)
{
	assert(!strcmp(name, "filesize"));
	length = value;
	published++;
	return 0;
}

#include "adapter.h"

static void deliver(ip_addr_t *peer, u16_t port, const void *data, size_t size)
{
	struct pbuf *pkt = pbuf_alloc(PBUF_RAW, size, PBUF_RAM);

	assert(pkt && pbuf_take(pkt, data, size) == ERR_OK);
	pcb.recv(NULL, &pcb, pkt, peer, port);
}

static void finish(void)
{
	tftp_cleanup();
	for (int i = 0; i < 4; i++)
		assert(!timers[i]);
}

static void check_names(void)
{
	char plain[] = "image.itb", host[] = "192.0.2.1:boot";
	char full[] = "192.0.2.1:1069:boot", extra[] = "host:69:file:extra";
	char high[] = "host:65536:file", nfs[] = "host:69:file";
	char *ip, *name;
	u16 port = 69;

	assert(!net_lwip_parse_bootfile(plain, &ip, &port, &name));
	assert(!ip && !strcmp(name, plain) && port == 69);
	assert(!net_lwip_parse_bootfile(host, &ip, NULL, &name));
	assert(!strcmp(name, "boot") && !strcmp(ip, "192.0.2.1"));
	assert(!net_lwip_parse_bootfile(full, &ip, &port, &name));
	assert(!strcmp(name, "boot") && !strcmp(ip, "192.0.2.1") && port == 1069);
	assert(net_lwip_parse_bootfile(extra, &ip, &port, &name) < 0);
	assert(net_lwip_parse_bootfile(high, &ip, &port, &name) < 0);
	assert(net_lwip_parse_bootfile(nfs, &ip, NULL, &name) < 0);
}

int main(void)
{
	static const char options[] = "\0\6BLKSIZE\0" "8\0tsize\0" "8";
	static const char size_only[] = "\0\6tsize\0" "513";
	static const char oversized[] = "\0\6blksize\0" "1469";
	static const char duplicate[] = "\0\6tsize\0" "1\0tsize\0" "2";
	static const char request[] = "\0\1image\0octet\0tsize\0" "0";
	static const char wrq[] = "\0\2image\0octet";
	static const char block[] = "\0\3\0\1" "abcdefgh";
	static const char end[] = "\0\3\0\2";
	struct tftp_ctx ctx = { .daddr = (ulong)ram };
	char data[516] = { 0, 3, 0, 1 };

	check_names();
	assert(tftp_init_client(&tftp_context) == ERR_OK);
	tftp_client_set_blksize(1468);
	assert(tftp_get(&ctx, &server, 69, "image", TFTP_MODE_OCTET) == ERR_OK);
	deliver(&other, 123, options, sizeof(options));
	deliver(&server, 123, options, 2);
	deliver(&server, 123, duplicate, sizeof(duplicate));
	deliver(&server, 123, oversized, sizeof(oversized));
	deliver(&server, 123, options, sizeof(options) - 1);
	assert(tftp_req.fname && tftp_state.port == 0 && !ctx.size);
	deliver(&server, 123, options, sizeof(options));
	deliver(&server, 123, options, sizeof(options));
	assert(!tftp_req.fname && tftp_state.port == 123 && payload_size() == 8);
	deliver(&server, 124, block, sizeof(block) - 1);
	deliver(&server, 123, data, sizeof(data));
	assert(!ctx.size && !published);
	deliver(&server, 123, block, sizeof(block) - 1);
	deliver(&server, 123, block, sizeof(block) - 1);
	assert(ctx.size == 8 && !memcmp(ram, "abcdefgh", 8) && !published);
	deliver(&server, 123, end, sizeof(end) - 1);
	assert(ctx.done == SUCCESS && published == 1 && length == 8);
	finish();

	ctx = (struct tftp_ctx){ .daddr = (ulong)ram };
	assert(tftp_init_client(&tftp_context) == ERR_OK);
	tftp_client_set_blksize(1468);
	assert(tftp_get(&ctx, &server, 69, "image", TFTP_MODE_OCTET) == ERR_OK);
	deliver(&server, 101, size_only, sizeof(size_only));
	assert(payload_size() == 512);
	deliver(&server, 101, data, sizeof(data));
	deliver(&server, 101, end, sizeof(end) - 1);
	assert(ctx.done == FAILURE && published == 1);
	finish();

	ctx = (struct tftp_ctx){ .daddr = (ulong)ram };
	assert(tftp_init_client(&tftp_context) == ERR_OK);
	tftp_client_set_blksize(512);
	assert(tftp_get(&ctx, &server, 69, "image", TFTP_MODE_OCTET) == ERR_OK);
	assert(response_length == sizeof(request) && !memcmp(response, request, sizeof(request)));
	deliver(&server, 150, data, sizeof(data));
	assert(tftp_state.port == 150 && ctx.size == 512 && !ctx.done);
	deliver(&server, 150, end, sizeof(end) - 1);
	assert(ctx.done == SUCCESS && length == 512 && published == 2);
	finish();

	ctx = (struct tftp_ctx){ .daddr = (ulong)ram, .is_server = true };
	tftpsrv_active_ctx = &ctx;
	assert(tftp_init_server(&tftp_context) == ERR_OK);
	deliver(&server, 99, wrq, sizeof(wrq));
	assert(ctx.wrq_accepted);
	deliver(&server, 99, wrq, sizeof(wrq));
	assert(response_length == 4 && !memcmp(response, "\0\4\0\0", 4));
	deliver(&server, 99, block, sizeof(block) - 1);
	deliver(&server, 99, wrq, sizeof(wrq));
	assert(!tftp_state.handle && ctx.done == SUCCESS && published == 3);
	finish();
	ctx = (struct tftp_ctx){ .daddr = (ulong)ram, .is_server = true };
	assert(tftp_init_server(&tftp_context) == ERR_OK);
	deliver(&server, 99, wrq, sizeof(wrq));
	tftp_state.timer = TFTP_TIMEOUT_MSECS / TFTP_TIMER_MSECS;
	sys_untimeout(tftp_tmr, NULL);
	tftp_tmr(NULL);
	assert(ctx.done == FAILURE && !tftp_state.pending_wrq && published == 3);
	finish();
	puts("PASS: lwIP transfer IDs, option negotiation, lengths, timers and boot filenames");
	return 0;
}
