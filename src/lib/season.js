// Snow on the screensaver from December 1st to mid-January (the 15th included), every year
export function snowSeason(date = new Date()) {
  const month = date.getMonth() // 0 = January
  return month === 11 || (month === 0 && date.getDate() <= 15)
}
