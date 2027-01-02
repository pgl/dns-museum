package main

import (
	"bytes"
	"compress/gzip"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func writeLog(t *testing.T, dir, name string, data []byte) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(dir, name), data, 0600); err != nil {
		t.Fatal(err)
	}
}

func compressedLog(t *testing.T, data string) []byte {
	t.Helper()
	var b bytes.Buffer
	gz := gzip.NewWriter(&b)
	if _, err := gz.Write([]byte(data)); err != nil {
		t.Fatal(err)
	}
	if err := gz.Close(); err != nil {
		t.Fatal(err)
	}
	return b.Bytes()
}

func TestReadLogsOrderAndPartialLine(t *testing.T) {
	dir := t.TempDir()
	writeLog(t, dir, liveLog, []byte("live\npartial"))
	writeLog(t, dir, "dns.museum-2027-01-02T03-00-00-time.log", []byte("middle\n\n"))
	writeLog(t, dir, "dns.museum-2027-01-01T03-00-00-size.log.gz", compressedLog(t, "oldest\n"))
	writeLog(t, dir, "unrelated.log", []byte("ignore\n"))
	writeLog(t, dir, "other.museum-2027-01-01T03-00-00-size.log.gz", []byte("not gzip"))
	writeLog(t, dir, "dns.museum-not-a-timestamp-size.log", []byte("ignore\n"))
	var got []string
	err := readLogs(dir, func(line []byte) { got = append(got, string(line)) })
	if err != nil {
		t.Fatal(err)
	}
	want := []string{"oldest", "middle", "", "live", "partial"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestReadLogsMissingLive(t *testing.T) {
	err := readLogs(t.TempDir(), func([]byte) { t.Fatal("unexpected line") })
	if err == nil || !strings.Contains(err.Error(), "required live log") {
		t.Fatalf("expected missing-live error, got %v", err)
	}
}

func TestReadLogsBadGzip(t *testing.T) {
	for _, kind := range []string{"header", "checksum", "truncated"} {
		t.Run(kind, func(t *testing.T) {
			dir := t.TempDir()
			writeLog(t, dir, liveLog, nil)
			data := compressedLog(t, "old\n")
			switch kind {
			case "header":
				data = []byte("bad gzip")
			case "checksum":
				data[len(data)-8] ^= 0xff
			case "truncated":
				data = data[:len(data)-4]
			}
			writeLog(t, dir, "dns.museum-2027-01-01T03-00-00-size.log.gz", data)
			err := readLogs(dir, func([]byte) {})
			if err == nil || !strings.Contains(err.Error(), "log") {
				t.Fatalf("expected gzip error, got %v", err)
			}
		})
	}
}

func TestReadLogsSnapshotAllowsAppend(t *testing.T) {
	dir := t.TempDir()
	writeLog(t, dir, liveLog, []byte("first\npartial"))
	var got []string
	err := readLogs(dir, func(line []byte) {
		got = append(got, string(line))
		if len(got) == 1 {
			f, err := os.OpenFile(filepath.Join(dir, liveLog), os.O_APPEND|os.O_WRONLY, 0600)
			if err != nil {
				t.Fatal(err)
			}
			if _, err := f.WriteString("-completed\nnew\n"); err != nil {
				t.Fatal(err)
			}
			if err := f.Close(); err != nil {
				t.Fatal(err)
			}
		}
	})
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, []string{"first", "partial"}) {
		t.Fatalf("read beyond snapshot: %q", got)
	}
}

func TestReadLogsDetectsChanges(t *testing.T) {
	for _, change := range []string{"rotate", "truncate", "replace", "new rotation"} {
		t.Run(change, func(t *testing.T) {
			dir := t.TempDir()
			path := filepath.Join(dir, liveLog)
			writeLog(t, dir, liveLog, []byte("first\nsecond\n"))
			changed := false
			err := readLogs(dir, func([]byte) {
				if changed {
					return
				}
				changed = true
				switch change {
				case "rotate", "replace":
					if err := os.Rename(path, filepath.Join(dir, "dns.museum-2027-01-02T03-00-00-size.log")); err != nil {
						t.Fatal(err)
					}
					if change == "replace" {
						writeLog(t, dir, liveLog, []byte("new\n"))
					}
				case "truncate":
					if err := os.Truncate(path, 0); err != nil {
						t.Fatal(err)
					}
				case "new rotation":
					writeLog(t, dir, "dns.museum-2027-01-02T03-00-00-size.log", []byte("new\n"))
				}
			})
			if err == nil || !strings.Contains(err.Error(), "retry") {
				t.Fatalf("expected actionable change error, got %v", err)
			}
		})
	}
}

func TestReadLogsRejectsDuplicateRotation(t *testing.T) {
	dir := t.TempDir()
	writeLog(t, dir, liveLog, nil)
	name := "dns.museum-2027-01-02T03-00-00-size.log"
	writeLog(t, dir, name, []byte("duplicate\n"))
	writeLog(t, dir, name+".gz", compressedLog(t, "duplicate\n"))
	err := readLogs(dir, func([]byte) { t.Fatal("unexpected line") })
	if err == nil || !strings.Contains(err.Error(), "duplicate rotation") {
		t.Fatalf("expected duplicate rotation error, got %v", err)
	}
}
