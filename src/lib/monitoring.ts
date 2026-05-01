
class ServiceMonitor {
  async checkHealth() {
    const metrics = {
      apiLatency: await this.measureApiLatency(),
      cacheHitRate: await this.getCacheHitRate(),
      errorRate: await this.getErrorRate(),
      costPerSite: await this.calculateCostPerSite()
    }

    if (metrics.errorRate > 0.05) {
      await this.sendAlert('High error rate detected')
    }

    await this.storeMetrics(metrics)
  }
} 