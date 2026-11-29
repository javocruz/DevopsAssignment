ALTER TABLE dbo.bets
ADD strategy NVARCHAR(32) NOT NULL CONSTRAINT df_bets_strategy DEFAULT 'edge_v1';
