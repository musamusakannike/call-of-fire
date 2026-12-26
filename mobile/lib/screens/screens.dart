import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';

import '../game/asset_cache.dart';
import '../game/engine.dart';
import '../game/models.dart';
import '../ui/game_painter.dart';
import '../ui/touch_controls.dart';

const Color kBg = Color(0xFF0E121A);
const Color kPanel = Color(0xFF161D2A);
const Color kBorder = Color(0xFF3E5676);
const Color kAccent = Color(0xFFFF8A2A);
const Color kAccentBright = Color(0xFFFFBA49);
const Color kCyan = Color(0xFF38C8F5);
const Color kDanger = Color(0xFFEB444C);
const Color kSuccess = Color(0xFF3ED68C);

class AppProgress {
  static final GameSettings settings = GameSettings();
  static int unlockedLevel = 0;
  static final Map<String, int> stars = {};
}

class TitleScreen extends StatelessWidget {
  const TitleScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBg,
      body: SafeArea(
        child: Stack(
          children: [
            // Flanking Kenney operatives
            Positioned(
              left: 48,
              top: 0,
              bottom: 0,
              child: Center(
                child: Image.asset('assets/sprites/soldier_machine.png', width: 96, fit: BoxFit.contain),
              ),
            ),
            Positioned(
              right: 48,
              top: 0,
              bottom: 0,
              child: Center(
                child: Transform.flip(
                  flipX: true,
                  child: Image.asset('assets/sprites/robot_silencer.png', width: 96, fit: BoxFit.contain),
                ),
              ),
            ),
            Center(
              child: SingleChildScrollView(
                padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text(
                      'CALL OF FIRE',
                      style: TextStyle(
                        fontFamily: 'KenneyFuture',
                        fontSize: 40,
                        color: kAccentBright,
                        shadows: [Shadow(color: kAccent, offset: Offset(2, 2), blurRadius: 8)],
                      ),
                    ),
                    const SizedBox(height: 6),
                    const Text(
                      'MOBILE EDITION  |  ECHOES  |  OVERCLOCK  |  LIVING ARENA',
                      style: TextStyle(fontFamily: 'KenneyNarrow', fontSize: 12, color: kCyan),
                    ),
                    const SizedBox(height: 22),
                    Wrap(
                      spacing: 12,
                      runSpacing: 12,
                      alignment: WrapAlignment.center,
                      children: [
                        _MenuCard(
                          title: 'STORY CAMPAIGN',
                          subtitle: '3 Acts • 13 Missions • 3 Bosses',
                          accent: true,
                          onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const StorySelectScreen())),
                        ),
                        _MenuCard(
                          title: 'ENDLESS SURVIVAL',
                          subtitle: 'Waves • 1-of-3 Upgrades • Elites',
                          onTap: () => Navigator.push(
                            context,
                            MaterialPageRoute(
                              builder: (_) => const GameplayScreen(
                                mode: 'endless',
                                levelAssetPath: 'assets/data/levels/endless_arena.json',
                              ),
                            ),
                          ),
                        ),
                        _MenuCard(
                          title: 'VERSUS AI',
                          subtitle: '1–7 Bots • FFA or Teams',
                          onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const VersusLobbyScreen())),
                        ),
                        _MenuCard(
                          title: 'SETTINGS',
                          subtitle: 'Touch UI Scale • Shake • Difficulty',
                          onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MenuCard extends StatelessWidget {
  final String title;
  final String subtitle;
  final bool accent;
  final VoidCallback onTap;

  const _MenuCard({
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.accent = false,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Container(
        width: 245,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: BoxDecoration(
          color: accent ? const Color(0xFF944412) : kPanel,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: accent ? kAccentBright : kBorder, width: 2),
        ),
        child: Column(
          children: [
            Text(
              title,
              style: const TextStyle(fontFamily: 'KenneyFuture', fontSize: 15, color: Colors.white),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 4),
            Text(
              subtitle,
              style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 11, color: Color(0xFFB8C8DC)),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
}

class StorySelectScreen extends StatefulWidget {
  const StorySelectScreen({super.key});

  @override
  State<StorySelectScreen> createState() => _StorySelectScreenState();
}

class _StorySelectScreenState extends State<StorySelectScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(
        backgroundColor: kPanel,
        title: const Text('STORY CAMPAIGN', style: TextStyle(fontFamily: 'KenneyFuture', color: kAccentBright)),
      ),
      body: GridView.builder(
        padding: const EdgeInsets.all(16),
        gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
          maxCrossAxisExtent: 260,
          childAspectRatio: 2.6,
          crossAxisSpacing: 12,
          mainAxisSpacing: 12,
        ),
        itemCount: kStoryLevels.length,
        itemBuilder: (context, idx) {
          final lv = kStoryLevels[idx];
          final unlocked = idx <= AppProgress.unlockedLevel + 12; // all playable on mobile for instant fun, stars tracked!
          final st = AppProgress.stars[lv.id] ?? 0;
          final actLbl = lv.act == 0 ? 'TUTORIAL' : 'ACT ${lv.act}';
          return InkWell(
            onTap: unlocked
                ? () async {
                    await Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => GameplayScreen(mode: 'story', levelAssetPath: lv.assetPath),
                      ),
                    );
                    if (mounted) setState(() {});
                  }
                : null,
            child: Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: kPanel,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: st > 0 ? kSuccess : kBorder, width: 2),
              ),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Text(lv.name, style: const TextStyle(fontFamily: 'KenneyFuture', fontSize: 12, color: Colors.white), overflow: TextOverflow.ellipsis),
                  const SizedBox(height: 4),
                  Text(
                    '$actLbl • ${lv.objective.toUpperCase()} • ${"*" * st}${"-" * (3 - st)}',
                    style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 10, color: kCyan),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class VersusLobbyScreen extends StatefulWidget {
  const VersusLobbyScreen({super.key});

  @override
  State<VersusLobbyScreen> createState() => _VersusLobbyScreenState();
}

class _VersusLobbyScreenState extends State<VersusLobbyScreen> {
  static const maps = [
    ('Safehouse Yard', 'assets/data/levels/test_arena.json'),
    ('Estate Compound', 'assets/data/levels/versus_foundry.json'),
    ('Blackout Lab House', 'assets/data/levels/versus_lab.json'),
    ('Endless Safehouse', 'assets/data/levels/endless_arena.json'),
  ];
  int mapIdx = 0;
  int bots = 5;
  String diff = AppProgress.settings.difficulty;
  bool teams = false;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(
        backgroundColor: kPanel,
        title: const Text('VERSUS AI LOBBY', style: TextStyle(fontFamily: 'KenneyFuture', color: kAccentBright)),
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 540),
            child: Column(
              children: [
                _row('MAP', maps[mapIdx].$1, () => setState(() => mapIdx = (mapIdx + 1) % maps.length)),
                _row('AI BOTS', '$bots BOTS', () => setState(() => bots = bots >= 7 ? 1 : bots + 1)),
                _row('DIFFICULTY', diff, () {
                  final i = (kDifficulties.indexOf(diff) + 1) % kDifficulties.length;
                  setState(() => diff = kDifficulties[i]);
                }),
                _row('MODE', teams ? 'TEAMS' : 'FREE-FOR-ALL', () => setState(() => teams = !teams)),
                const SizedBox(height: 18),
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: kAccent,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(horizontal: 42, vertical: 14),
                  ),
                  onPressed: () => Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => GameplayScreen(
                        mode: 'versus',
                        levelAssetPath: maps[mapIdx].$2,
                        numBots: bots,
                        difficulty: diff,
                        teamMode: teams,
                      ),
                    ),
                  ),
                  child: const Text('LAUNCH MATCH', style: TextStyle(fontFamily: 'KenneyFuture', fontSize: 16)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _row(String lbl, String val, VoidCallback onTap) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: InkWell(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: BoxDecoration(
            color: kPanel,
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: kBorder, width: 1.5),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(lbl, style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 14, color: Colors.white)),
              Text('< $val >', style: const TextStyle(fontFamily: 'KenneyFuture', fontSize: 14, color: kAccentBright)),
            ],
          ),
        ),
      ),
    );
  }
}

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  @override
  Widget build(BuildContext context) {
    final s = AppProgress.settings;
    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(
        backgroundColor: kPanel,
        title: const Text('SETTINGS & TOUCH UI', style: TextStyle(fontFamily: 'KenneyFuture', color: kAccentBright)),
      ),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          _slider('TOUCH CONTROLS SCALE', s.controlScale, 0.75, 1.35, (v) => setState(() => s.controlScale = v)),
          _slider('TOUCH CONTROLS OPACITY', s.controlOpacity, 0.35, 1.0, (v) => setState(() => s.controlOpacity = v)),
          _slider('SCREEN SHAKE', s.screenShake, 0.0, 1.5, (v) => setState(() => s.screenShake = v)),
          SwitchListTile(
            title: const Text('DAMAGE NUMBERS', style: TextStyle(fontFamily: 'KenneyNarrow', color: Colors.white)),
            value: s.damageNumbers,
            activeThumbColor: kAccent,
            onChanged: (v) => setState(() => s.damageNumbers = v),
          ),
          SwitchListTile(
            title: const Text('REDUCED MOTION', style: TextStyle(fontFamily: 'KenneyNarrow', color: Colors.white)),
            value: s.reducedMotion,
            activeThumbColor: kAccent,
            onChanged: (v) => setState(() => s.reducedMotion = v),
          ),
        ],
      ),
    );
  }

  Widget _slider(String title, double val, double min, double max, ValueChanged<double> onChanged) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('$title: ${(val * 100).round()}%', style: const TextStyle(fontFamily: 'KenneyNarrow', color: Colors.white)),
        Slider(value: val, min: min, max: max, activeColor: kAccent, onChanged: onChanged),
      ],
    );
  }
}

class GameplayScreen extends StatefulWidget {
  final String mode;
  final String levelAssetPath;
  final int numBots;
  final String? difficulty;
  final bool teamMode;

  const GameplayScreen({
    super.key,
    required this.mode,
    required this.levelAssetPath,
    this.numBots = 5,
    this.difficulty,
    this.teamMode = false,
  });

  @override
  State<GameplayScreen> createState() => _GameplayScreenState();
}

class _GameplayScreenState extends State<GameplayScreen> with SingleTickerProviderStateMixin {
  late GameEngine engine;
  late Ticker _ticker;
  Duration _lastTick = Duration.zero;
  bool _loading = true;
  bool _paused = false;

  @override
  void initState() {
    super.initState();
    engine = GameEngine(
      mode: widget.mode,
      levelAssetPath: widget.levelAssetPath,
      settings: AppProgress.settings,
      numBots: widget.numBots,
      difficulty: widget.difficulty,
      teamMode: widget.teamMode,
    );
    _ticker = createTicker(_onTick);
    _boot();
  }

  Future<void> _boot() async {
    await Future.wait([GameAssetCache.instance.preloadAll(), engine.init()]);
    if (!mounted) return;
    setState(() => _loading = false);
    _ticker.start();
  }

  void _onTick(Duration elapsed) {
    if (_paused || !engine.ready) {
      _lastTick = elapsed;
      return;
    }
    final dt = _lastTick == Duration.zero ? 1 / 60.0 : (elapsed - _lastTick).inMicroseconds / 1e6;
    _lastTick = elapsed;
    engine.update(dt);
    if (engine.matchOver && engine.victory && widget.mode == 'story') {
      final prev = AppProgress.stars[engine.levelId] ?? 0;
      if (engine.starsEarned > prev) AppProgress.stars[engine.levelId] = engine.starsEarned;
      if (engine.levelIndex + 1 > AppProgress.unlockedLevel) {
        AppProgress.unlockedLevel = engine.levelIndex + 1;
      }
    }
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _ticker.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Scaffold(
        backgroundColor: kBg,
        body: Center(child: CircularProgressIndicator(color: kAccent)),
      );
    }

    final sc = AppProgress.settings.controlScale;
    final op = AppProgress.settings.controlOpacity;
    final p = engine.player;
    final slot = p.currentSlot;
    final joySize = 132.0 * sc;
    final btnSize = 54.0 * sc;

    return Scaffold(
      backgroundColor: kBg,
      body: Stack(
        fit: StackFit.expand,
        children: [
          // 1. Live 60 FPS Game World Canvas
          CustomPaint(painter: GameWorldPainter(engine, GameAssetCache.instance)),

          // 2. Top Tactical HUD
          SafeArea(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  // Left: Health, Overclock & Objective
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                    decoration: BoxDecoration(
                      color: kPanel.withValues(alpha: 0.85),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: p.overclockActive ? kCyan : kBorder, width: 1.5),
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(engine.objectiveText(), style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 11, color: kAccentBright)),
                        const SizedBox(height: 4),
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            _bar(120, 10, p.hp / p.maxHp, p.hp > p.maxHp * 0.35 ? kSuccess : kDanger, 'HP ${p.hp.toInt()}'),
                            const SizedBox(width: 8),
                            _bar(92, 10, p.overclockMeter / 100.0, p.overclockHoldTime > 3.5 ? const Color(0xFFFF50B4) : kCyan, 'OC ${p.overclockMeter.toInt()}%'),
                          ],
                        ),
                      ],
                    ),
                  ),

                  // Center: Living Arena warning or Boss HP bar
                  Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (engine.currentArenaEvent != null)
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                          decoration: BoxDecoration(
                            color: kPanel.withValues(alpha: 0.9),
                            borderRadius: BorderRadius.circular(6),
                            border: Border.all(color: kDanger, width: 1.5),
                          ),
                          child: Text(
                            engine.currentArenaEvent!.warningTimer > 0
                                ? 'WARNING: ${engine.currentArenaEvent!.label} (${engine.currentArenaEvent!.warningTimer.toStringAsFixed(1)}s)'
                                : 'ACTIVE: ${engine.currentArenaEvent!.label}',
                            style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 11, color: kDanger),
                          ),
                        ),
                      if (engine.boss != null && engine.boss!.alive)
                        Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: _bar(
                            210,
                            16,
                            engine.boss!.hp / engine.boss!.maxHp,
                            kDanger,
                            '${engine.boss!.name} P${engine.boss!.bossPhase}/3',
                          ),
                        ),
                    ],
                  ),

                  // Right: Weapon strip & Pause button
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: kPanel.withValues(alpha: 0.85),
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: kBorder, width: 1.5),
                        ),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Text(slot.spec.name, style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 11, color: kAccentBright)),
                            Text(
                              p.reloadTimer > 0
                                  ? 'RELOAD ${p.reloadTimer.toStringAsFixed(1)}s'
                                  : '${slot.mag} / ${slot.spec.infiniteReserve ? "INF" : slot.reserve}',
                              style: const TextStyle(fontFamily: 'KenneyFuture', fontSize: 13, color: Colors.white),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 8),
                      KenneyActionButton(
                        size: 42,
                        opacity: 0.92,
                        iconAsset: 'assets/controls/icon_pause.png',
                        label: '',
                        onPressed: () => setState(() => _paused = !_paused),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),

          // 3. Bottom-Left: Kenney Move Virtual Joystick + Weapon Switch
          Positioned(
            left: 20,
            bottom: 18,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                KenneyJoystick(
                  size: joySize,
                  opacity: op,
                  padAsset: 'assets/controls/joystick_circle_pad_a.png',
                  nubAsset: 'assets/controls/joystick_circle_nub_a.png',
                  activeTint: kCyan,
                  onChanged: (dx, dy, _) {
                    engine.moveX = dx;
                    engine.moveY = dy;
                  },
                ),
                const SizedBox(width: 10),
                KenneyActionButton(
                  size: btnSize * 0.9,
                  opacity: op,
                  iconAsset: 'assets/controls/icon_arrow.png',
                  label: 'WEAPON',
                  badge: '${p.weaponIdx + 1}/5',
                  onPressed: engine.triggerNextWeapon,
                ),
              ],
            ),
          ),

          // 4. Bottom-Right: Kenney Aim & Auto-Fire Twin-Stick + Ergonomic Action Arc
          Positioned(
            right: 20,
            bottom: 18,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        KenneyActionButton(
                          size: btnSize,
                          opacity: op,
                          iconAsset: 'assets/controls/icon_fire.png',
                          label: 'OVERCLOCK',
                          badge: '${p.overclockMeter.toInt()}%',
                          ready: p.overclockMeter >= 25 || p.overclockActive,
                          highlighted: p.overclockActive,
                          accentColor: kCyan,
                          hexagon: true,
                          onPressed: engine.triggerOverclock,
                        ),
                        const SizedBox(width: 8),
                        KenneyActionButton(
                          size: btnSize,
                          opacity: op,
                          iconAsset: 'assets/controls/icon_burst.png',
                          label: 'GRENADE',
                          badge: '${p.grenades}',
                          ready: p.grenades > 0 && p.grenadeCooldown <= 0,
                          onPressed: engine.triggerGrenade,
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        KenneyActionButton(
                          size: btnSize,
                          opacity: op,
                          iconAsset: 'assets/controls/icon_melee.png',
                          label: 'MELEE',
                          ready: p.meleeCooldown <= 0,
                          onPressed: engine.triggerMelee,
                        ),
                        const SizedBox(width: 8),
                        KenneyActionButton(
                          size: btnSize,
                          opacity: op,
                          iconAsset: 'assets/controls/icon_jump.png',
                          label: 'DASH',
                          ready: p.dashCooldown <= 0,
                          accentColor: kSuccess,
                          onPressed: engine.triggerDash,
                        ),
                        const SizedBox(width: 8),
                        KenneyActionButton(
                          size: btnSize,
                          opacity: op,
                          iconAsset: 'assets/controls/icon_arrow_rotate.png',
                          label: 'RELOAD',
                          ready: slot.canReload() && p.reloadTimer <= 0,
                          onPressed: engine.triggerReload,
                        ),
                      ],
                    ),
                  ],
                ),
                const SizedBox(width: 12),
                KenneyJoystick(
                  size: joySize,
                  opacity: op,
                  padAsset: 'assets/controls/joystick_circle_pad_b.png',
                  nubAsset: 'assets/controls/joystick_circle_nub_b.png',
                  centerIconAsset: 'assets/controls/icon_crosshair.png',
                  activeTint: kAccent,
                  onChanged: (dx, dy, active) {
                    engine.aimX = dx;
                    engine.aimY = dy;
                    engine.touchFiring = active && (dx * dx + dy * dy > 0.08);
                  },
                ),
              ],
            ),
          ),

          // 5. Story Dialogue Banner (tap to advance/skip)
          if (engine.activeDialogue != null)
            Positioned(
              left: 160,
              right: 160,
              top: 66,
              child: GestureDetector(
                onTap: () => setState(engine.skipDialogue),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  decoration: BoxDecoration(
                    color: kPanel.withValues(alpha: 0.94),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: kCyan, width: 2),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(engine.activeDialogue!['speaker']!, style: const TextStyle(fontFamily: 'KenneyFuture', fontSize: 12, color: kAccentBright)),
                      const SizedBox(height: 2),
                      Text(engine.activeDialogue!['text']!, style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 12, color: Colors.white)),
                    ],
                  ),
                ),
              ),
            ),

          // 6. Endless 1-of-3 Upgrade Picker Overlay
          if (engine.pendingUpgrade)
            Container(
              color: const Color(0xCC060A12),
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text('WAVE ${engine.endlessWave} CLEARED — CHOOSE UPGRADE', style: const TextStyle(fontFamily: 'KenneyFuture', fontSize: 20, color: kAccentBright)),
                    const SizedBox(height: 16),
                    Wrap(
                      spacing: 12,
                      runSpacing: 12,
                      alignment: WrapAlignment.center,
                      children: [
                        for (final up in engine.upgradeChoices)
                          _MenuCard(
                            title: up['name'] as String,
                            subtitle: up['desc'] as String,
                            accent: true,
                            onTap: () => setState(() => engine.applyUpgrade(up)),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ),

          // 7. Pause or Results Overlay
          if (_paused || engine.matchOver)
            Container(
              color: const Color(0xCC060A12),
              child: Center(
                child: Container(
                  width: 340,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: kPanel,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: engine.matchOver ? (engine.victory ? kSuccess : kDanger) : kAccent, width: 2),
                  ),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        engine.matchOver
                            ? (engine.victory ? 'MISSION ACCOMPLISHED' : 'MISSION FAILED')
                            : 'PAUSED',
                        style: TextStyle(
                          fontFamily: 'KenneyFuture',
                          fontSize: 20,
                          color: engine.matchOver ? (engine.victory ? kSuccess : kDanger) : kAccentBright,
                        ),
                      ),
                      if (engine.matchOver) ...[
                        const SizedBox(height: 8),
                        Text(engine.resultSummary, style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 13, color: Colors.white), textAlign: TextAlign.center),
                        const SizedBox(height: 4),
                        Text('KILLS: ${engine.totalKills}  |  SCORE: ${engine.totalScore}', style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 12, color: kCyan)),
                      ],
                      const SizedBox(height: 16),
                      if (!engine.matchOver)
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton(
                            style: ElevatedButton.styleFrom(backgroundColor: kAccent, foregroundColor: Colors.white),
                            onPressed: () => setState(() => _paused = false),
                            child: const Text('RESUME', style: TextStyle(fontFamily: 'KenneyFuture')),
                          ),
                        ),
                      const SizedBox(height: 8),
                      SizedBox(
                        width: double.infinity,
                        child: OutlinedButton(
                          style: OutlinedButton.styleFrom(foregroundColor: Colors.white, side: const BorderSide(color: kBorder)),
                          onPressed: () => Navigator.pop(context),
                          child: const Text('BACK TO MENU', style: TextStyle(fontFamily: 'KenneyFuture')),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _bar(double w, double h, double frac, Color col, String label) {
    return Container(
      width: w,
      height: h + 6,
      decoration: BoxDecoration(color: const Color(0xFF0E141E), borderRadius: BorderRadius.circular(4)),
      child: Stack(
        alignment: Alignment.centerLeft,
        children: [
          FractionallySizedBox(
            widthFactor: frac.clamp(0.0, 1.0),
            child: Container(decoration: BoxDecoration(color: col, borderRadius: BorderRadius.circular(4))),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 5),
            child: Text(label, style: const TextStyle(fontFamily: 'KenneyNarrow', fontSize: 10, color: Colors.white)),
          ),
        ],
      ),
    );
  }
}
