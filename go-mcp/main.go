package main

import (
	"context"
	"log"
	"os"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type StatsInput struct{}

type StatusCount struct {
	Status string `json:"status"`
	Count  int    `json:"count"`
}

type StatsOutput struct {
	Total    int           `json:"total"`
	ByStatus []StatusCount `json:"by_status"`
}

func main() {
	ctx := context.Background()

	dsn := os.Getenv("DATABASE_URL")
	if dsn == "" {
		dsn = "postgresql://postgres:secret@localhost:5434/ai_chat"
	}

	pool, err := pgxpool.New(ctx, dsn)
	if err != nil {
		log.Fatal(err)
	}
	defer pool.Close()

	server := mcp.NewServer(&mcp.Implementation{Name: "application-stats", Version: "1.0.0"}, nil)

	mcp.AddTool(server, &mcp.Tool{
		Name:        "applications_stats",
		Description: "Статистика по откликам пользователя: сколько всего и сколько в каждом статусе",
	}, func(ctx context.Context, req *mcp.CallToolRequest, in StatsInput) (*mcp.CallToolResult, StatsOutput, error) {
		rows, err := pool.Query(ctx, "SELECT status, count(*) FROM applications GROUP BY status")
		if err != nil {
			return nil, StatsOutput{}, err
		}
		defer rows.Close()

		out := StatsOutput{ByStatus: []StatusCount{}}

		for rows.Next() {
			var s StatusCount
			if err := rows.Scan(&s.Status, &s.Count); err != nil {
				return nil, StatsOutput{}, err
			}

			out.Total += s.Count
			out.ByStatus = append(out.ByStatus, s)
		}
		return nil, out, rows.Err()
	})

	if err := server.Run(ctx, &mcp.StdioTransport{}); err != nil {
		log.Fatal(err)
	}
}