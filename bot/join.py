import asyncio
from playwright.async_api import async_playwright

async def join_teams_meeting(url: str, bot_name: str, participant_tracker=None):
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=[
                "--use-fake-ui-for-media-stream",
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--autoplay-policy=no-user-gesture-required",
            ]
        )

        context = await browser.new_context(
            permissions=["microphone", "camera"],
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )

        page = await context.new_page()
        await page.add_init_script("window.open = () => null;")

        print("[Bot] Navigating to meeting URL...")
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(4)

        # Step 1: Dismiss popup
        for btn_text in ["Cancel", "Stay here", "Continue on this browser", "Join on the web"]:
            try:
                await page.click(f"text={btn_text}", timeout=3000)
                print(f"[Bot] Dismissed popup: '{btn_text}'")
                await asyncio.sleep(1)
                break
            except Exception:
                continue

        await asyncio.sleep(2)

        # Step 2: Click join button
        for btn_text in ["Join now", "Join meeting", "Join", "Continue"]:
            try:
                await page.click(f"text={btn_text}", timeout=4000)
                print(f"[Bot] Clicked: '{btn_text}'")
                break
            except Exception:
                continue

        await asyncio.sleep(3)

        # Step 3: Enter name if prompted
        for selector in [
            "input[placeholder*='name']",
            "input[placeholder*='Name']",
            "input[placeholder*='Your name']",
            "input[type='text']",
        ]:
            try:
                el = page.locator(selector).first
                await el.wait_for(state="visible", timeout=3000)
                await el.fill(bot_name)
                print(f"[Bot] Entered name: {bot_name}")
                await asyncio.sleep(1)
                break
            except Exception:
                continue

        # Step 4: Turn off mic and camera
        for label in ["Mute microphone", "Mute", "Turn off camera", "Camera"]:
            try:
                btn = page.locator(f"[aria-label*='{label}']").first
                state = await btn.get_attribute("aria-pressed", timeout=2000)
                if state == "true":
                    await btn.click()
                    print(f"[Bot] Turned off: {label}")
            except Exception:
                continue

        await asyncio.sleep(1)

        # Step 5: Final join
        for join_text in ["Join now", "Join meeting", "Join", "Enter"]:
            try:
                await page.click(f"text={join_text}", timeout=4000)
                print(f"[Bot] Final join: '{join_text}'")
                break
            except Exception:
                continue

        print("[Bot] [OK] Inside meeting - listening. Press Ctrl+C to stop.")

        # Step 6: Extract participant names dynamically
        if participant_tracker:
            await asyncio.sleep(3)
            print("[Bot] Detecting meeting participants...")
            try:
                # Multiple selector strategies to find participant names
                selectors = [
                    "[role='option'][class*='participant']",  # Participant list items
                    "[data-tid*='participant']",  # Teams participant elements
                    "[class*='peopleList'] [class*='item']",  # People list
                    "[aria-label*='participant']",  # Aria-labeled participants
                    "div[title]",  # Elements with title (often contains names)
                ]
                
                detected_names = set()
                for selector in selectors:
                    try:
                        items = page.locator(selector)
                        count = await items.count()
                        if count > 0:
                            print(f"[Bot] Checking selector: {selector} (found {count} items)")
                            for i in range(min(count, 20)):
                                try:
                                    # Try multiple ways to get text
                                    text = await items.nth(i).text_content()
                                    if not text:
                                        text = await items.nth(i).get_attribute("aria-label")
                                    if not text:
                                        text = await items.nth(i).get_attribute("title")
                                    
                                    if text:
                                        # Clean up the text
                                        name = text.strip().split('\n')[0].strip()
                                        # Filter out bot name and invalid entries
                                        if (name and 
                                            name != bot_name and 
                                            len(name) > 1 and 
                                            len(name) < 50 and
                                            not any(x in name.lower() for x in ["join", "mute", "camera", "share", "record"])):
                                            detected_names.add(name)
                                except:
                                    pass
                    except:
                        pass
                
                # Add detected names to tracker
                if detected_names:
                    for name in list(detected_names)[:4]:  # Max 4 participants
                        participant_tracker.add_participant(name)
                        print(f"[Bot] Detected participant: {name}")
                else:
                    print("[Bot] No participant names detected yet (using Participant 1, 2, etc.)")
                    
            except Exception as e:
                print(f"[Bot] Could not extract participants: {e}")

        # Step 7: Keep alive — NEVER exit unless page crashes or Ctrl+C
        try:
            while True:
                await asyncio.sleep(10)
                # Check if page is still alive
                try:
                    await page.title()  # will throw if page crashed
                except Exception:
                    print("[Bot] Page crashed — exiting")
                    break
        except asyncio.CancelledError:
            pass
        except KeyboardInterrupt:
            pass
        finally:
            print("[Bot] Closing browser...")
            try:
                await browser.close()
            except Exception:
                pass
                pass