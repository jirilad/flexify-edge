
class ForecastScheduler {
  private readonly batchSize = 50
  private readonly delayBetweenBatches = 1000 // ms

  async processSites(sites: Site[]) {
    // Rozdělení do dávek pro optimalizaci API volání
    const batches = chunk(sites, this.batchSize)
    
    for (const batch of batches) {
      await Promise.all(
        batch.map(site => this.processSite(site))
      )
      await delay(this.delayBetweenBatches)
    }
  }

  private async processSite(site: Site) {
    // Kontrola, zda potřebujeme aktualizovat předpověď
    const lastForecast = await this.getLastForecast(site)
    if (this.shouldUpdateForecast(lastForecast)) {
      await this.updateForecast(site)
    }
  }
} 