// Diagnostic tests for MiniGate Solo 4.7.3. Run only on a separate source copy.
// No network I/O. Inject HTTP transport results, call dnsReply and checkControls.
package main

import (
	"bytes"
	"context"
	"crypto/x509"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/miekg/dns"
)

func TestIncidentDoH(t *testing.T) {
	cases := []struct {
		name   string
		target uint16
		pause  time.Duration
		want   string
		n      int32
	}{
		{"upstream_servfail", dns.TypeNS, 0, "SERVFAIL", 1},
		{"bad_certificate", dns.TypePTR, 0, "SERVFAIL", 1},
		{"lost_permit", dns.TypeNS, 0, "SERVFAIL", 1},
		{"normal", dns.TypeNS, 0, "NOERROR", 1},
		{"second_try_2s", dns.TypeNS, 2 * time.Second, "NOERROR", 2},
		{"second_try_3s", dns.TypeNS, 3 * time.Second, "SERVFAIL", 2},
		{"both_time_out", dns.TypePTR, 5 * time.Second, "SERVFAIL", 2},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()
			g := newSampleRelay(t)
			g.healthy.Store(time.Now().Add(30 * time.Second).UnixMilli())
			g.monoAudit.Store(30000)
			var calls atomic.Int32
			var remaining atomic.Int64
			var targetResult atomic.Int32
			targetResult.Store(-1)
			g.tr.RegisterProtocol("https", dnsMock(func(r *http.Request) (*http.Response, error) {
				raw, e := io.ReadAll(r.Body)
				r.Body.Close()
				var q dns.Msg
				if e != nil || q.Unpack(raw) != nil || len(q.Question) != 1 || r.URL.String() != resolverURL {
					return nil, fmt.Errorf("unexpected request")
				}
				kind := q.Question[0].Qtype
				rr := digNS
				if kind == dns.TypePTR {
					rr = digPTR
				}
				ans := new(dns.Msg)
				ans.SetReply(&q)
				rec, e := dns.NewRR(strings.TrimSpace(rr))
				if e != nil {
					return nil, e
				}
				ans.Answer = []dns.RR{rec}
				if kind == tc.target {
					n := calls.Add(1)
					switch tc.name {
					case "upstream_servfail":
						ans.SetRcode(&q, dns.RcodeServerFailure)
						ans.Answer = nil
					case "bad_certificate":
						return nil, x509.UnknownAuthorityError{}
					case "lost_permit":
						g.healthy.Store(0)
					case "normal":
					default:
						if n == 1 {
							<-r.Context().Done()
							return nil, r.Context().Err()
						}
						dl, _ := r.Context().Deadline()
						remaining.Store(time.Until(dl).Milliseconds())
						select {
						case <-r.Context().Done():
							return nil, r.Context().Err()
						case <-time.After(tc.pause):
						}
					}
				}
				body, err := ans.Pack()
				if err != nil {
					return nil, err
				}
				return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": []string{"application/dns-message"}}, Body: io.NopCloser(bytes.NewReader(body))}, nil
			}))
			before, mon := g.until.Load(), g.monoLease.Load()
			start := time.Now()
			var result error
			if tc.name == "lost_permit" {
				a := sendDNS(t, g, qDNS("example.com.", tc.target), false)
				targetResult.Store(int32(a.Rcode))
				if g.available() {
					t.Fatal("grant survived loss of audit")
				}
			} else {
				result = g.checkControls(g.ctx, func(ctx context.Context, _ machine, _ string, args ...string) (string, error) {
					kind := uint16(dns.TypeNS)
					if args[len(args)-1] == "PTR" {
						kind = dns.TypePTR
					}
					q := new(dns.Msg)
					q.SetQuestion(args[len(args)-2], kind)
					raw, e := q.Pack()
					if e != nil {
						return "", e
					}
					var m dns.Msg
					if e = m.Unpack(g.dnsReply(raw, false)); e != nil {
						return "", e
					}
					if kind == tc.target {
						targetResult.Store(int32(m.Rcode))
					}
					out := strings.Replace(digOK, "NOERROR", dns.RcodeToString[m.Rcode], 1)
					if len(m.Answer) > 0 {
						out += m.Answer[0].String()
					}
					return out, nil
				})
			}
			took := time.Since(start).Milliseconds()
			got := dns.RcodeToString[int(targetResult.Load())]
			expected := tc.want
			if tc.name == "second_try_3s" && dnsReplyBudget == 9*time.Second {
				expected = "NOERROR"
			}
			t.Logf("RESULT case=%s budget_ms=%d outcome=%s elapsed_ms=%d second_ms=%d calls=%d control=%v", tc.name, dnsReplyBudget.Milliseconds(), got, took, remaining.Load(), calls.Load(), result)
			if got != expected || calls.Load() != tc.n || before != g.until.Load() || mon != g.monoLease.Load() {
				t.Fatal("unexpected outcome")
			}
			if tc.name != "lost_permit" && (result == nil) != (got == "NOERROR") {
				t.Fatal("incorrect decision")
			}
			if tc.name == "both_time_out" && took < min(dnsReplyBudget.Milliseconds(), int64(8520))-80 {
				t.Fatal("test did not hit budget")
			}
		})
	}
}
