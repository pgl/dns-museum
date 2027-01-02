package main

import (
	"bufio"
	"compress/gzip"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

const liveLog = "dns.museum.log"

var rotationName = regexp.MustCompile(`^dns\.museum-[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}-[0-9]{2}-[0-9]{2}(\.[0-9]+)?-(size|time)\.log(\.gz)?$`)

type logSnapshot struct {
	name string
	info os.FileInfo
}

func snapshotLogs(dir string) ([]logSnapshot, error) {
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, fmt.Errorf("list Caddy logs in %s: %w", dir, err)
	}
	var logs []logSnapshot
	seen := make(map[string]bool)
	live := false
	for _, entry := range entries {
		name := entry.Name()
		if name != liveLog && !rotationName.MatchString(name) {
			continue
		}
		info, err := entry.Info()
		if err != nil {
			return nil, fmt.Errorf("stat log %s: %w", name, err)
		}
		if !info.Mode().IsRegular() {
			return nil, fmt.Errorf("log %s is not a regular file", name)
		}
		key := strings.TrimSuffix(name, ".gz")
		if seen[key] {
			return nil, fmt.Errorf("duplicate rotation %s and %s.gz: keep only one copy and retry", key, key)
		}
		seen[key] = true
		live = live || name == liveLog
		logs = append(logs, logSnapshot{name, info})
	}
	if !live {
		return nil, fmt.Errorf("required live log %s is missing from %s", liveLog, dir)
	}
	return logs, nil
}

// readLogs reads a fixed snapshot of the live log after its older rotations.
// Each callback receives one line without its newline, including any final
// partial line. The callback must consume the bytes before it returns.
func readLogs(dir string, consume func([]byte)) error {
	logs, err := snapshotLogs(dir)
	if err != nil {
		return err
	}
	for _, log := range logs {
		if err := readLog(filepath.Join(dir, log.name), log, consume); err != nil {
			return err
		}
	}
	after, err := snapshotLogs(dir)
	if err != nil {
		return fmt.Errorf("logs changed while reading; retry: %w", err)
	}
	if len(after) != len(logs) {
		return fmt.Errorf("logs rotated while reading; retry with a stable log set")
	}
	for i, log := range logs {
		current := after[i]
		if log.name != current.name || !sameLog(log, current.info) {
			return fmt.Errorf("log %s changed or rotated while reading; retry", log.name)
		}
	}
	return nil
}

func sameLog(log logSnapshot, info os.FileInfo) bool {
	if !os.SameFile(log.info, info) {
		return false
	}
	if log.name == liveLog {
		return info.Size() >= log.info.Size()
	}
	return info.Size() == log.info.Size() && info.ModTime().Equal(log.info.ModTime())
}

func readLog(path string, log logSnapshot, consume func([]byte)) error {
	f, err := os.Open(path)
	if err != nil {
		return fmt.Errorf("open log %s (check permissions or retry after rotation): %w", path, err)
	}
	defer f.Close()
	info, err := f.Stat()
	if err != nil {
		return fmt.Errorf("stat open log %s: %w", path, err)
	}
	if !sameLog(log, info) {
		return fmt.Errorf("log %s changed or rotated before reading; retry", path)
	}
	var input io.Reader = io.LimitReader(f, log.info.Size())
	if strings.HasSuffix(log.name, ".gz") {
		gz, err := gzip.NewReader(input)
		if err != nil {
			return fmt.Errorf("open gzip log %s: %w", path, err)
		}
		defer gz.Close()
		input = gz
	}
	reader := bufio.NewReader(input)
	for {
		line, err := reader.ReadBytes('\n')
		if len(line) > 0 {
			if line[len(line)-1] == '\n' {
				line = line[:len(line)-1]
			}
			consume(line)
		}
		if err == io.EOF {
			return nil
		}
		if err != nil {
			return fmt.Errorf("read log %s (check disk or gzip integrity): %w", path, err)
		}
	}
}
