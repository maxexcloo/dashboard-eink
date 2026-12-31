# Draws the Rooms zip as built, with shared.liquid compressed, and again with the readable shared.liquid in its place:
# every design has to come out the same to the pixel. Run it with `mise run test:packed`, inside the trmnlp container.
require "/app/lib/trmnlp/firefox_driver"
require "/app/lib/trmnlp/screenshot"
require "fileutils"
require "tmpdir"
require "yaml"
require "zip"

# Setting the scale is the last thing the script in shared.liquid does.
DRAWN = "document.readyState === 'complete' && document.querySelector('.poster').style.transform"
WORK = Dir.mktmpdir

files = Zip::File.open("dist/rooms.zip") { |zip| zip.entries.to_h { [it.name, it.get_input_stream.read] } }
abort "dist/rooms.zip is not packed" unless files["src/shared.liquid"].include?("DecompressionStream")
readable = files.merge("src/shared.liquid" => File.read("shared.liquid"))
pages = { packed: files, readable: }.to_h do |kind, sources|
  sources.each do |name, content|
    FileUtils.mkdir_p(File.dirname("#{WORK}/#{kind}/#{name}"))
    File.binwrite("#{WORK}/#{kind}/#{name}", content)
  end
  system("trmnlp", "build", "--quiet", "--dir", "#{WORK}/#{kind}", exception: true)
  [kind, File.read("#{WORK}/#{kind}/_build/full.html")]
end

styles = YAML.load(files["src/settings.yml"])["custom_fields"].find { it["keyname"] == "style" }["options"].flat_map(&:values)

# Drawing keeps a core busy, so there is one browser for each of the runner's four.
styles.each_slice((styles.size / 4.0).ceil).with_index do |some, i|
  fork do
    driver = TRMNLP::FirefoxDriver.build
    screenshot = TRMNLP::Screenshot.new(pool: nil)
    # Opened from one address, pages share the framework's stylesheet and the fonts.
    page = "#{WORK}/#{i}.html"
    draw = lambda do |html|
      File.write(page, "\uFEFF#{html}") # the mark says it is UTF-8, as the page itself does not
      screenshot.show(driver, html, 800, 480, wait_for: DRAWN, wait_for_timeout: 15, url: "file://#{page}")
      File.binread(screenshot.capture(driver).path)
    end
    some.each do |style|
      tries = 0
      begin
        packed, plain = pages.values.map { |html| draw.(html.sub(/data-style="[^"]*"/, %(data-style="&quot;#{style}&quot;"))) }
        raise TRMNLP::RenderError, "the packed recipe draws differently" unless packed == plain
      rescue TRMNLP::RenderError, Selenium::WebDriver::Error::WebDriverError => error # may only be a font that never arrived
        retry if (tries += 1) < 3
        abort "#{style}: #{error.message}"
      end
    end
  end
end
abort "The packed recipe is broken" unless Process.waitall.all? { |_, status| status.success? }
puts "#{styles.size} designs draw the same packed and readable"
