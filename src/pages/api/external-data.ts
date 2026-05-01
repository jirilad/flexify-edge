import { ExternalDataClient } from '@/lib/external-data-client'
import { createClient } from '@supabase/supabase-js'

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_ROLE_KEY!
)

export default async function handler(req, res) {
  const client = new ExternalDataClient(process.env.EXTERNAL_DATA_SERVICE_URL!)
  
  // Získání dat
  const forecasts = await client.getForecast('openweather')
  const prices = await client.getOTEPrices()
  
  // Uložení do Supabase
  await supabase
    .from('forecasts')
    .upsert(forecasts)

  await supabase
    .from('prices')
    .upsert(prices)

  res.status(200).json({ success: true })
} 