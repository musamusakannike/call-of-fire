import 'dart:convert';
import 'dart:math' as math;
import 'package:flutter/services.dart';

import 'models.dart';

const Map<String, List<dynamic>> _kPropDefaults = {
  // [tileKey, w, h, hp, solid, pushable, mass, destructible]
  'crate': ['crate', 52.0, 52.0, 90.0, true, true, 1.3, true],
  'crate_small': ['crate_small', 42.0, 42.0, 65.0, true, true, 0.85, true],
  'barrel': ['barrel_explosive', 46.0, 46.0, 45.0, true, true, 1.15, true],
  'barrel_metal': ['barrel_metal', 46.0, 46.0, 120.0, true, true, 1.5, true],
  'table': ['table_wood', 62.0, 56.0, 100.0, true, true, 1.4, true],
  'table_round': ['table_round', 54.0, 54.0, 90.0, true, true, 1.2, true],
  'table_cloth': ['table_cloth', 62.0, 56.0, 90.0, true, true, 1.3, true],
  'desk': ['table_desk', 62.0, 56.0, 110.0, true, true, 1.6, true],
  'sofa': ['sofa_green', 64.0, 50.0, 130.0, true, true, 1.9, true],
  'sofa_dark': ['sofa_dark', 64.0, 50.0, 130.0, true, true, 1.9, true],
  'chair': ['chair_green', 44.0, 44.0, 55.0, true, true, 0.7, true],
  'chair_blue': ['chair_blue', 44.0, 44.0, 55.0, true, true, 0.7, true],
  'chair_orange': ['chair_orange', 44.0, 44.0, 55.0, true, true, 0.7, true],
  'plant': ['plant', 44.0, 44.0, 40.0, true, true, 0.65, true],
  'kitchen_counter': ['kitchen_counter', 60.0, 58.0, 9999.0, true, false, 10.0, false],
  'kitchen_sink': ['kitchen_sink', 60.0, 58.0, 9999.0, true, false, 10.0, false],
  'kitchen_stove': ['kitchen_stove', 60.0, 58.0, 9999.0, true, false, 10.0, false],
  'bush': ['bush', 62.0, 62.0, 9999.0, false, false, 10.0, false],
  'bush_small': ['bush_small', 46.0, 46.0, 9999.0, false, false, 10.0, false],
  'rock': ['rock', 48.0, 48.0, 9999.0, true, false, 10.0, false],
  'door': ['door_energy_h', 58.0, 58.0, 9999.0, true, false, 10.0, false],
  'switch': ['switch_off', 42.0, 42.0, 9999.0, false, false, 10.0, false],
  'trap': ['trap', 44.0, 44.0, 9999.0, false, false, 10.0, false],
};

class GameEngine {
  final String mode; // story, endless, versus
  final String levelAssetPath;
  final String difficulty;
  final int numBots;
  final bool teamMode;
  final GameSettings settings;
  final int seed;

  late math.Random rng;
  late Map<String, WeaponSpec> weaponSpecs;
  late List<Map<String, dynamic>> upgradePool;

  // Map data
  String levelId = '';
  String levelName = 'CALL OF FIRE';
  int levelIndex = 0;
  String objective = 'eliminate';
  String theme = 'house';
  double parTime = 90;
  double holdDuration = 22;
  List<String> grid = [];
  int rows = 0, cols = 0;
  double mapW = 0, mapH = 0;
  List<Map<String, dynamic>> decorData = [];
  List<double>? goalZone; // [wx, wy, r]
  bool arenaEventsEnabled = true;

  // Entities
  late Actor player;
  final List<Actor> actors = [];
  final List<WorldProp> props = [];
  final List<Pickup> pickups = [];
  final List<Projectile> projectiles = [];
  final List<Grenade> grenades = [];
  final List<Particle> particles = [];
  final List<Tracer> tracers = [];
  final List<Decal> decals = [];
  final List<FloatingNum> floatingNums = [];
  Actor? boss;

  // Camera
  double camX = 0, camY = 0;
  double shakeMag = 0, shakeX = 0, shakeY = 0;

  // Living Arena
  double arenaCooldown = 16.0;
  ArenaEvent? currentArenaEvent;
  final List<GasZone> gasZones = [];
  double blackoutAlpha = 0;
  bool lockdownActive = false;

  // Progression & State
  double elapsed = 0;
  int frameIndex = 0;
  int totalKills = 0;
  int totalScore = 0;
  double holdProgress = 0;
  double echoIntervalTimer = 18.0;
  bool matchOver = false;
  bool victory = false;
  String resultSummary = '';
  int starsEarned = 0;

  // Dialogue
  final List<Map<String, String>> dialogueQueue = [];
  Map<String, String>? activeDialogue;

  // Endless
  int endlessWave = 1;
  int endlessToSpawn = 0;
  double endlessSpawnTimer = 0;
  bool pendingUpgrade = false;
  List<Map<String, dynamic>> upgradeChoices = [];

  // Live touch inputs
  double moveX = 0, moveY = 0;
  double aimX = 0, aimY = 0;
  bool touchFiring = false;

  bool ready = false;

  GameEngine({
    required this.mode,
    required this.levelAssetPath,
    required this.settings,
    String? difficulty,
    this.numBots = 5,
    this.teamMode = false,
    int? seed,
  })  : difficulty = difficulty ?? settings.difficulty,
        seed = seed ?? math.Random().nextInt(899999) + 100000 {
    rng = math.Random(this.seed);
  }

  Future<void> init() async {
    final wRaw = jsonDecode(await rootBundle.loadString('assets/data/weapons.json')) as Map<String, dynamic>;
    weaponSpecs = {for (final e in wRaw.entries) e.key: WeaponSpec.fromJson(e.value as Map<String, dynamic>)};
    final uRaw = jsonDecode(await rootBundle.loadString('assets/data/upgrades.json')) as List;
    upgradePool = uRaw.cast<Map<String, dynamic>>();

    final lvl = jsonDecode(await rootBundle.loadString(levelAssetPath)) as Map<String, dynamic>;
    levelId = (lvl['id'] ?? 'arena') as String;
    levelName = (lvl['name'] ?? 'ARENA') as String;
    levelIndex = ((lvl['level_index'] ?? 0) as num).toInt();
    objective = (lvl['objective'] ?? 'eliminate') as String;
    theme = (lvl['theme'] ?? 'house') as String;
    parTime = ((lvl['par_time'] ?? 90) as num).toDouble();
    holdDuration = ((lvl['hold_duration'] ?? 22) as num).toDouble();
    arenaEventsEnabled = (lvl['arena_events'] ?? true) as bool;
    echoIntervalTimer = ((lvl['echo_interval'] ?? 18) as num).toDouble();

    grid = (lvl['grid'] as List).cast<String>();
    rows = grid.length;
    cols = grid.isNotEmpty ? grid[0].length : 0;
    mapW = cols * kTileSize;
    mapH = rows * kTileSize;
    decorData = ((lvl['decor'] ?? []) as List).cast<Map<String, dynamic>>();

    if (lvl['goal_zone'] != null) {
      final gz = lvl['goal_zone'] as List;
      goalZone = [
        ((gz[0] as num).toDouble() + 0.5) * kTileSize,
        ((gz[1] as num).toDouble() + 0.5) * kTileSize,
        gz.length > 2 ? (gz[2] as num).toDouble() : 84.0,
      ];
    }

    for (final d in ((lvl['dialogue'] ?? []) as List)) {
      dialogueQueue.add({
        'speaker': (d['speaker'] ?? 'COMMAND') as String,
        'text': (d['text'] ?? '') as String,
      });
    }
    if (dialogueQueue.isNotEmpty) {
      activeDialogue = dialogueQueue.removeAt(0);
    }

    // Props
    final propsRaw = (lvl['props'] ?? []) as List;
    for (int i = 0; i < propsRaw.length; i++) {
      final pd = propsRaw[i] as Map<String, dynamic>;
      final kind = (pd['kind'] ?? 'crate') as String;
      final def = _kPropDefaults[kind] ?? _kPropDefaults['crate']!;
      props.add(WorldProp(
        id: (pd['id'] ?? 'p_$i') as String,
        kind: kind,
        tileKey: (pd['tile'] ?? def[0]) as String,
        x: ((pd['col'] as num).toDouble() + 0.5) * kTileSize,
        y: ((pd['row'] as num).toDouble() + 0.5) * kTileSize,
        w: ((pd['w'] ?? def[1]) as num).toDouble(),
        h: ((pd['h'] ?? def[2]) as num).toDouble(),
        hp: ((pd['hp'] ?? def[3]) as num).toDouble(),
        solid: (pd['solid'] ?? def[4]) as bool,
        pushable: (pd['pushable'] ?? def[5]) as bool,
        mass: ((pd['mass'] ?? def[6]) as num).toDouble(),
        destructible: (pd['destructible'] ?? def[7]) as bool,
        angle: ((pd['angle'] ?? 0) as num).toDouble(),
        lockedBy: (pd['locked_by'] ?? '') as String,
        targetId: (pd['target_id'] ?? '') as String,
        orientation: (pd['orientation'] ?? 'h') as String,
      ));
    }

    // Pickups
    for (final pk in ((lvl['pickups'] ?? []) as List)) {
      pickups.add(Pickup(
        pk['kind'] as String,
        ((pk['col'] as num).toDouble() + 0.5) * kTileSize,
        ((pk['row'] as num).toDouble() + 0.5) * kTileSize,
        ((pk['value'] ?? 35) as num).toDouble(),
      ));
    }

    // Player
    final spawns = (lvl['player_spawns'] as List?) ?? [[2, 8]];
    final p0 = spawns[0] as List;
    player = Actor(
      id: 'player_0',
      name: 'ALPHA-1',
      x: ((p0[0] as num).toDouble() + 0.5) * kTileSize,
      y: ((p0[1] as num).toDouble() + 0.5) * kTileSize,
      weapons: [for (final wid in kWeaponOrder) WeaponSlot(weaponSpecs[wid]!)],
      team: 0,
      isPlayer: true,
      charSprite: 'soldier',
      maxHp: mode == 'versus' ? 110 : 130,
      speed: 295,
    );
    actors.add(player);
    camX = player.x;
    camY = player.y;

    // Enemies / Bots
    const botSprites = ['hitman', 'robot', 'man_brown', 'man_old', 'zombie'];
    const personalities = ['rusher', 'sniper', 'ambusher', 'support', 'coward'];

    if (mode == 'story') {
      final enemiesRaw = (lvl['enemies'] ?? []) as List;
      for (int i = 0; i < enemiesRaw.length; i++) {
        final ed = enemiesRaw[i] as Map<String, dynamic>;
        _spawnBot(
          'enemy_$i',
          ((ed['col'] as num).toDouble() + 0.5) * kTileSize,
          ((ed['row'] as num).toDouble() + 0.5) * kTileSize,
          99,
          (ed['personality'] ?? personalities[i % personalities.length]) as String,
          (ed['weapon'] ?? 'pistol') as String,
          (ed['sprite'] ?? botSprites[i % botSprites.length]) as String,
          ((ed['hp'] ?? 75) as num).toDouble(),
        );
      }
      if (lvl['boss'] != null) {
        final bd = lvl['boss'] as Map<String, dynamic>;
        boss = _spawnBot(
          'boss_0',
          ((bd['col'] as num).toDouble() + 0.5) * kTileSize,
          ((bd['row'] as num).toDouble() + 0.5) * kTileSize,
          99,
          'rusher',
          (bd['weapon'] ?? 'rifle') as String,
          (bd['sprite'] ?? 'robot') as String,
          ((bd['hp'] ?? 600) as num).toDouble(),
          isBoss: true,
          name: (bd['name'] ?? 'WARDEN MK-IV') as String,
        );
        boss!.radius = 25;
      }
    } else if (mode == 'endless') {
      _startEndlessWave(1);
    } else {
      // Versus AI
      final allSpawns = <List<double>>[
        for (final sp in spawns) [((sp[0] as num).toDouble() + 0.5) * kTileSize, ((sp[1] as num).toDouble() + 0.5) * kTileSize],
        for (final en in ((lvl['enemies'] ?? []) as List))
          [((en['col'] as num).toDouble() + 0.5) * kTileSize, ((en['row'] as num).toDouble() + 0.5) * kTileSize],
      ];
      for (int i = 0; i < numBots; i++) {
        final sp = allSpawns[(i + 1) % allSpawns.length];
        final tm = teamMode ? ((i + 1) % 2) : (10 + i);
        _spawnBot(
          'bot_$i',
          sp[0],
          sp[1],
          tm,
          personalities[i % personalities.length],
          kWeaponOrder[i % 4],
          botSprites[i % botSprites.length],
          100,
          name: 'BOT-${i + 1}',
        );
      }
    }

    ready = true;
  }

  Actor _spawnBot(
    String id,
    double x,
    double y,
    int team,
    String personality,
    String weaponId,
    String sprite,
    double hp, {
    bool isBoss = false,
    String name = 'HOSTILE',
    String? eliteMod,
  }) {
    final diffHp = switch (difficulty) {
      'Easy' => 0.8,
      'Hard' => 1.15,
      'Nightmare' => 1.35,
      _ => 1.0,
    };
    final bot = Actor(
      id: id,
      name: eliteMod != null ? '[$eliteMod] $name' : name,
      x: x,
      y: y,
      weapons: [for (final wid in kWeaponOrder) WeaponSlot(weaponSpecs[wid]!)],
      team: team,
      charSprite: sprite,
      maxHp: hp * diffHp * (eliteMod == 'JUGGERNAUT' ? 1.7 : 1.0),
      speed: isBoss ? 195 : 225,
      isBoss: isBoss,
      eliteMod: eliteMod,
      personality: personality,
    );
    if (eliteMod == 'HASTE') {
      bot.speedMult = 1.3;
      bot.fireRateMult = 1.25;
    } else if (eliteMod == 'VAMPIRIC') {
      bot.lifeSteal = 10;
    }
    final wIdx = kWeaponOrder.indexOf(weaponId);
    if (wIdx >= 0) bot.weaponIdx = wIdx;
    actors.add(bot);
    return bot;
  }

  bool isSolidTile(int c, int r) {
    if (r < 0 || r >= rows || c < 0 || c >= cols) return true;
    final ch = grid[r][c];
    return ch == '#' || ch == 'W' || ch == '|' || ch == '-';
  }

  bool isOpaqueTile(int c, int r) {
    if (r < 0 || r >= rows || c < 0 || c >= cols) return true;
    return grid[r][c] == '#';
  }

  bool hasLineOfSight(double x1, double y1, double x2, double y2) {
    final dx = x2 - x1;
    final dy = y2 - y1;
    final dist = math.sqrt(dx * dx + dy * dy);
    if (dist < 1) return true;
    final steps = math.max(2, (dist / 18.0).floor());
    for (int i = 1; i < steps; i++) {
      final t = i / steps;
      final c = ((x1 + dx * t) / kTileSize).floor();
      final r = ((y1 + dy * t) / kTileSize).floor();
      if (isOpaqueTile(c, r)) return false;
    }
    return true;
  }

  (double, double, bool) resolveCircle(double x, double y, double radius, [List<Rect>? extra]) {
    bool hit = false;
    final minC = math.max(0, ((x - radius) / kTileSize).floor() - 1);
    final maxC = math.min(cols - 1, ((x + radius) / kTileSize).floor() + 1);
    final minR = math.max(0, ((y - radius) / kTileSize).floor() - 1);
    final maxR = math.min(rows - 1, ((y + radius) / kTileSize).floor() + 1);

    for (int r = minR; r <= maxR; r++) {
      for (int c = minC; c <= maxC; c++) {
        if (!isSolidTile(c, r)) continue;
        final rx = c * kTileSize;
        final ry = r * kTileSize;
        final cx = x.clamp(rx, rx + kTileSize);
        final cy = y.clamp(ry, ry + kTileSize);
        final dx = x - cx;
        final dy = y - cy;
        final d2 = dx * dx + dy * dy;
        if (d2 < radius * radius) {
          hit = true;
          if (d2 > 1e-6) {
            final d = math.sqrt(d2);
            final push = radius - d;
            x += (dx / d) * push;
            y += (dy / d) * push;
          } else {
            x += radius;
          }
        }
      }
    }
    if (extra != null) {
      for (final rect in extra) {
        final cx = x.clamp(rect.left, rect.right);
        final cy = y.clamp(rect.top, rect.bottom);
        final dx = x - cx;
        final dy = y - cy;
        final d2 = dx * dx + dy * dy;
        if (d2 < radius * radius) {
          hit = true;
          if (d2 > 1e-6) {
            final d = math.sqrt(d2);
            final push = radius - d;
            x += (dx / d) * push;
            y += (dy / d) * push;
          } else {
            x += radius;
          }
        }
      }
    }
    x = x.clamp(radius, math.max(radius, mapW - radius));
    y = y.clamp(radius, math.max(radius, mapH - radius));
    return (x, y, hit);
  }

  // Player actions triggered by Kenney touch buttons
  void triggerDash() {
    if (!player.alive || player.dashCooldown > 0 || player.dashTimer > 0) return;
    double dx = moveX, dy = moveY;
    final mag = math.sqrt(dx * dx + dy * dy);
    if (mag < 0.1) {
      final rad = player.angleDeg * math.pi / 180.0;
      dx = math.cos(rad);
      dy = math.sin(rad);
    } else {
      dx /= mag;
      dy /= mag;
    }
    player.dashDirX = dx;
    player.dashDirY = dy;
    player.dashTimer = 0.16;
    player.invulnTimer = 0.24;
    player.dashCooldown = 1.25;
    _spawnBurst(player.x, player.y, const Color(0xFF38C8F5), 8, 160);
  }

  void triggerReload() {
    if (!player.alive || player.reloadTimer > 0) return;
    if (player.currentSlot.canReload()) {
      player.reloadTimer = player.currentWeapon.reloadTime / player.reloadMult;
    }
  }

  void triggerNextWeapon() {
    if (!player.alive) return;
    player.weaponIdx = (player.weaponIdx + 1) % player.weapons.length;
    player.reloadTimer = 0;
  }

  void selectWeapon(int idx) {
    if (!player.alive) return;
    player.weaponIdx = idx % player.weapons.length;
    player.reloadTimer = 0;
  }

  void triggerGrenade() => _throwGrenade(player);
  void triggerMelee() => _performMelee(player);

  void triggerOverclock() {
    if (!player.alive) return;
    if (player.overclockActive) {
      player.overclockActive = false;
      player.overclockHoldTime = 0;
    } else if (player.overclockMeter >= 25) {
      player.overclockActive = true;
      player.overclockHoldTime = 0;
    }
  }

  void skipDialogue() {
    if (dialogueQueue.isNotEmpty) {
      activeDialogue = dialogueQueue.removeAt(0);
    } else {
      activeDialogue = null;
    }
  }

  void applyUpgrade(Map<String, dynamic> up) {
    final stat = up['stat'] as String;
    final delta = (up['delta'] as num).toDouble();
    if (stat == 'max_hp') {
      player.maxHp += delta;
      player.hp = player.maxHp;
    } else if (stat == 'grenades') {
      player.maxGrenades += delta.toInt();
      player.grenades = player.maxGrenades;
      for (final s in player.weapons) {
        s.reserve = s.spec.reserveMax;
      }
    } else if (stat == 'overclock') {
      player.overclockMeter = (player.overclockMeter + delta).clamp(0, 100);
    } else if (stat == 'damage_mult') {
      player.damageMult += delta;
    } else if (stat == 'fire_rate_mult') {
      player.fireRateMult += delta;
    } else if (stat == 'speed_mult') {
      player.speedMult += delta;
    } else if (stat == 'reload_mult') {
      player.reloadMult += delta;
    } else if (stat == 'life_steal') {
      player.lifeSteal += delta;
    }
    pendingUpgrade = false;
    _startEndlessWave(endlessWave + 1);
  }

  void _startEndlessWave(int wave) {
    endlessWave = wave;
    endlessToSpawn = 4 + wave * 2;
    endlessSpawnTimer = 0.6;
    if (wave % 3 == 0) {
      final (sx, sy) = _pickFarSpawn();
      boss = _spawnBot(
        'miniboss_w$wave',
        sx,
        sy,
        99,
        'rusher',
        wave >= 6 ? 'rocket' : 'shotgun',
        'robot',
        280 + wave * 45.0,
        isBoss: true,
        name: 'APEX ENFORCER W$wave',
      );
      boss!.radius = 24;
    }
    if (wave >= 2 && player.echoHistory.length > 20) {
      _spawnEcho(player, corrupted: true);
    }
  }

  (double, double) _pickFarSpawn() {
    double bx = mapW * 0.5, by = mapH * 0.5, bestD = -1;
    for (int i = 0; i < 16; i++) {
      final c = 1 + rng.nextInt(math.max(1, cols - 2));
      final r = 1 + rng.nextInt(math.max(1, rows - 2));
      if (isSolidTile(c, r)) continue;
      final wx = (c + 0.5) * kTileSize;
      final wy = (r + 0.5) * kTileSize;
      final d = math.sqrt((wx - player.x) * (wx - player.x) + (wy - player.y) * (wy - player.y));
      if (d > bestD) {
        bestD = d;
        bx = wx;
        by = wy;
      }
    }
    return (bx, by);
  }

  void _spawnEcho(Actor src, {required bool corrupted}) {
    if (src.echoHistory.length < 10) return;
    final frames = List<EchoFrame>.from(src.echoHistory);
    final f0 = frames.first;
    final echo = Actor(
      id: 'echo_$frameIndex',
      name: corrupted ? 'CORRUPTED ECHO' : 'ECHO GHOST',
      x: f0.x,
      y: f0.y,
      weapons: [for (final wid in kWeaponOrder) WeaponSlot(weaponSpecs[wid]!)],
      team: corrupted ? 99 : src.team,
      charSprite: src.charSprite,
      maxHp: corrupted ? 65 : 85,
      speed: src.speed,
      isEcho: true,
      corruptedEcho: corrupted,
    );
    echo.echoPlayback = frames;
    actors.add(echo);
  }

  void update(double dt) {
    if (!ready || matchOver || pendingUpgrade) return;
    dt = dt.clamp(0.001, 0.05);
    frameIndex++;
    elapsed += dt;

    final enemyDt = player.overclockActive ? dt * 0.42 : dt;

    // Living Arena Director
    _updateArenaEvents(dt);

    // Switches, doors, traps
    final solidPropRects = <Rect>[];
    final activeSwitches = <String>{};
    for (final pr in props) {
      if (!pr.alive) continue;
      if (pr.hitFlash > 0) pr.hitFlash = math.max(0, pr.hitFlash - dt);
      if (pr.cooldown > 0) pr.cooldown = math.max(0, pr.cooldown - dt);
      if (pr.kind == 'switch') {
        pr.pressed = actors.any((a) =>
            a.alive && (a.isPlayer || (a.isEcho && !a.corruptedEcho)) && _dist(a.x, a.y, pr.x, pr.y) < 36);
        if (pr.pressed && pr.targetId.isNotEmpty) activeSwitches.add(pr.targetId);
      }
    }
    for (final pr in props) {
      if (!pr.alive) continue;
      if (pr.kind == 'door') {
        if (lockdownActive) {
          pr.isOpen = false;
        } else if (pr.lockedBy.isNotEmpty) {
          pr.isOpen = activeSwitches.contains(pr.id);
        } else {
          pr.isOpen = actors.any((a) => a.alive && _dist(a.x, a.y, pr.x, pr.y) < 68);
        }
        pr.solid = !pr.isOpen;
      }
      if (pr.solid) {
        solidPropRects.add(Rect.fromCenter(center: Offset(pr.x, pr.y), width: pr.w, height: pr.h));
      } else if (pr.kind == 'trap' && pr.cooldown <= 0) {
        for (final a in actors) {
          if (a.alive && _dist(a.x, a.y, pr.x, pr.y) < 28) {
            _damageActor(a, 24, null, 0, 0);
            pr.cooldown = 1.6;
            break;
          }
        }
      }
    }

    // Periodic Story Echo
    if (mode == 'story' && player.alive) {
      echoIntervalTimer -= dt;
      if (echoIntervalTimer <= 0) {
        echoIntervalTimer = 20.0;
        if (player.echoHistory.length > 25) _spawnEcho(player, corrupted: false);
      }
    }

    // Update player
    _updatePlayer(dt, solidPropRects);

    // Update bots & echoes
    for (final a in List<Actor>.from(actors)) {
      if (a.isPlayer) continue;
      if (a.isEcho) {
        _updateEcho(a, a.corruptedEcho ? enemyDt : dt);
      } else if (a.alive) {
        _updateBot(a, enemyDt, solidPropRects);
      } else if (mode == 'versus') {
        a.respawnTimer -= dt;
        if (a.respawnTimer <= 0) {
          a.x = a.spawnX;
          a.y = a.spawnY;
          a.hp = a.maxHp;
          a.alive = true;
          a.invulnTimer = 1.2;
        }
      }
    }
    actors.removeWhere((a) => a.isEcho && !a.alive);

    // Shiftable prop physics!
    _updateShiftableProps(dt);

    // Gas zone damage
    for (final gz in gasZones) {
      for (final a in actors) {
        if (a.alive && _dist(a.x, a.y, gz.x, gz.y) < gz.radius) {
          a.hp = math.max(1, a.hp - 14 * dt);
        }
      }
    }

    // Projectiles, grenades, pickups, particles
    _updateProjectiles(dt, enemyDt);
    _updateGrenades(dt, solidPropRects);
    _updatePickups(dt);
    _updateEffects(dt);
    _updateCamera(dt);
    _updateObjectives(dt);
  }

  void _updateArenaEvents(double dt) {
    if (!arenaEventsEnabled) return;
    gasZones.removeWhere((g) {
      g.ttl -= dt;
      return g.ttl <= 0;
    });

    if (currentArenaEvent == null) {
      blackoutAlpha = math.max(0, blackoutAlpha - dt * 160);
      lockdownActive = false;
      arenaCooldown -= dt;
      if (arenaCooldown <= 0) {
        arenaCooldown = 26.0;
        const kinds = ['blackout', 'lockdown', 'gas_leak', 'supply_drop'];
        final k = kinds[rng.nextInt(kinds.length)];
        currentArenaEvent = ArenaEvent(
          k,
          3.0,
          k == 'supply_drop' ? 4.0 : 10.0,
          mapW * (0.25 + rng.nextDouble() * 0.5),
          mapH * (0.25 + rng.nextDouble() * 0.5),
          175,
        );
      }
      return;
    }

    final ev = currentArenaEvent!;
    if (ev.warningTimer > 0) {
      ev.warningTimer -= dt;
      if (ev.warningTimer <= 0 && !ev.triggered) {
        ev.triggered = true;
        if (ev.kind == 'gas_leak') {
          gasZones.add(GasZone(ev.x, ev.y, ev.radius, ev.activeTimer));
        } else if (ev.kind == 'supply_drop') {
          pickups.add(Pickup('medkit', ev.x - 24, ev.y, 45));
          pickups.add(Pickup('ammo', ev.x + 24, ev.y, 40));
          pickups.add(Pickup('overclock', ev.x, ev.y + 24, 35));
        } else if (ev.kind == 'lockdown') {
          lockdownActive = true;
        }
      }
    } else {
      ev.activeTimer -= dt;
      if (ev.kind == 'blackout') blackoutAlpha = math.min(185, blackoutAlpha + dt * 240);
      if (ev.activeTimer <= 0) {
        lockdownActive = false;
        currentArenaEvent = null;
      }
    }
  }

  void _updateTimers(Actor a, double dt) {
    if (a.fireCooldown > 0) a.fireCooldown = math.max(0, a.fireCooldown - dt);
    if (a.meleeCooldown > 0) a.meleeCooldown = math.max(0, a.meleeCooldown - dt);
    if (a.meleeSwingTimer > 0) a.meleeSwingTimer = math.max(0, a.meleeSwingTimer - dt);
    if (a.grenadeCooldown > 0) a.grenadeCooldown = math.max(0, a.grenadeCooldown - dt);
    if (a.dashCooldown > 0) a.dashCooldown = math.max(0, a.dashCooldown - dt);
    if (a.invulnTimer > 0) a.invulnTimer = math.max(0, a.invulnTimer - dt);
    if (a.hitFlash > 0) a.hitFlash = math.max(0, a.hitFlash - dt);
    if (a.muzzleFlash > 0) a.muzzleFlash = math.max(0, a.muzzleFlash - dt);

    if (a.reloadTimer > 0) {
      a.reloadTimer -= dt;
      if (a.reloadTimer <= 0) {
        a.reloadTimer = 0;
        a.currentSlot.finishReload();
      }
    }
    if (a.overclockActive && a.alive) {
      a.overclockHoldTime += dt;
      a.overclockMeter -= dt * 15.0;
      if (a.overclockHoldTime > 3.5) {
        a.hp = math.max(1.0, a.hp - 11.0 * dt);
      }
      if (a.overclockMeter <= 0) {
        a.overclockMeter = 0;
        a.overclockActive = false;
        a.overclockHoldTime = 0;
      }
    }
  }

  void _updatePlayer(double dt, List<Rect> solidRects) {
    if (!player.alive) {
      player.respawnTimer -= dt;
      if (player.respawnTimer <= 0 && mode != 'endless') {
        player.x = player.spawnX;
        player.y = player.spawnY;
        player.hp = player.maxHp;
        player.alive = true;
        player.invulnTimer = 1.2;
      }
      return;
    }

    _updateTimers(player, dt);
    if (player.dashTimer > 0) {
      player.dashTimer = math.max(0, player.dashTimer - dt);
      player.vx = player.dashDirX * 760;
      player.vy = player.dashDirY * 760;
    } else {
      final ocBoost = player.overclockActive ? 1.22 : 1.0;
      final maxSpd = player.speed * player.speedMult * ocBoost;
      player.vx += moveX * 2200 * dt;
      player.vy += moveY * 2200 * dt;
      final drag = math.exp(-10.5 * dt);
      player.vx *= drag;
      player.vy *= drag;
      final spd = math.sqrt(player.vx * player.vx + player.vy * player.vy);
      if (spd > maxSpd) {
        player.vx = player.vx / spd * maxSpd;
        player.vy = player.vy / spd * maxSpd;
      }
    }

    final (nx, ny, _) = resolveCircle(player.x + player.vx * dt, player.y + player.vy * dt, player.radius, solidRects);
    player.x = nx;
    player.y = ny;

    if (aimX.abs() > 0.08 || aimY.abs() > 0.08) {
      player.angleDeg = (math.atan2(aimY, aimX) * 180 / math.pi) % 360;
    } else if (moveX.abs() > 0.1 || moveY.abs() > 0.1) {
      player.angleDeg = (math.atan2(moveY, moveX) * 180 / math.pi) % 360;
    }

    bool fired = false;
    if (touchFiring) {
      fired = _fireWeapon(player);
    }

    // Record 10s Echo history at 30 Hz
    player.echoSampleAccum += dt;
    if (player.echoSampleAccum >= 1.0 / 30.0) {
      player.echoSampleAccum -= 1.0 / 30.0;
      player.echoHistory.add(EchoFrame(player.x, player.y, player.angleDeg, fired, player.currentWeapon.id));
      if (player.echoHistory.length > 300) player.echoHistory.removeAt(0);
    }
  }

  void _updateBot(Actor bot, double dt, List<Rect> solidRects) {
    _updateTimers(bot, dt);
    Actor? target;
    double bestD = 1e9;
    for (final other in actors) {
      if (!other.alive || other.id == bot.id || other.team == bot.team) continue;
      final d = _dist(bot.x, bot.y, other.x, other.y);
      if (d < 560 && d < bestD && hasLineOfSight(bot.x, bot.y, other.x, other.y)) {
        bestD = d;
        target = other;
      }
    }

    double mx = 0, my = 0;
    if (target != null) {
      bot.aiHasLos = true;
      final dx = target.x - bot.x;
      final dy = target.y - bot.y;
      bot.angleDeg = (math.atan2(dy, dx) * 180 / math.pi) % 360;
      final pref = bot.personality == 'sniper' ? 360.0 : (bot.personality == 'rusher' ? 140.0 : 230.0);
      if (bestD > pref + 30) {
        mx = dx / bestD;
        my = dy / bestD;
      } else if (bestD < pref - 40) {
        mx = -dx / bestD;
        my = -dy / bestD;
      } else {
        // Strafe flank
        mx = -dy / bestD;
        my = dx / bestD;
      }
      if (bot.currentSlot.mag == 0 && bot.currentSlot.canReload()) {
        bot.reloadTimer = bot.currentWeapon.reloadTime;
      } else {
        _fireWeapon(bot);
      }
    } else {
      bot.aiHasLos = false;
      bot.aiRepathTimer -= dt;
      if (bot.aiRepathTimer <= 0 || _dist(bot.x, bot.y, bot.aiGoalX, bot.aiGoalY) < 48) {
        bot.aiRepathTimer = 1.6 + rng.nextDouble() * 1.4;
        if (player.alive && bot.team != player.team && rng.nextDouble() < 0.65) {
          bot.aiGoalX = player.x + (rng.nextDouble() - 0.5) * 180;
          bot.aiGoalY = player.y + (rng.nextDouble() - 0.5) * 180;
        } else {
          final c = 1 + rng.nextInt(math.max(1, cols - 2));
          final r = 1 + rng.nextInt(math.max(1, rows - 2));
          if (!isSolidTile(c, r)) {
            bot.aiGoalX = (c + 0.5) * kTileSize;
            bot.aiGoalY = (r + 0.5) * kTileSize;
          }
        }
      }
      final dx = bot.aiGoalX - bot.x;
      final dy = bot.aiGoalY - bot.y;
      final d = math.sqrt(dx * dx + dy * dy);
      if (d > 14) {
        mx = dx / d;
        my = dy / d;
        bot.angleDeg = (math.atan2(my, mx) * 180 / math.pi) % 360;
      }
    }

    // Boss 3-phase radial bursts
    if (bot.isBoss) {
      final frac = bot.hp / math.max(1, bot.maxHp);
      final np = frac > 0.66 ? 1 : (frac > 0.33 ? 2 : 3);
      if (np > bot.bossPhase) {
        bot.bossPhase = np;
        bot.speedMult = 1.0 + (np - 1) * 0.16;
        bot.fireRateMult = 1.0 + (np - 1) * 0.25;
        addShake(14);
        for (int k = 0; k < 12; k++) {
          final ang = (k / 12.0) * math.pi * 2;
          _spawnProjectile(bot, ang, 450, 20, 100, const Color(0xFFFF5A3C), 620, false, 0);
        }
      }
    }

    bot.vx = mx * bot.speed * bot.speedMult;
    bot.vy = my * bot.speed * bot.speedMult;
    final (nx, ny, _) = resolveCircle(bot.x + bot.vx * dt, bot.y + bot.vy * dt, bot.radius, solidRects);
    bot.x = nx;
    bot.y = ny;
  }

  void _updateEcho(Actor echo, double dt) {
    _updateTimers(echo, dt);
    echo.echoTtl -= dt;
    if (echo.echoTtl <= 0 || echo.echoPlaybackIdx >= echo.echoPlayback.length) {
      echo.alive = false;
      return;
    }
    final f = echo.echoPlayback[echo.echoPlaybackIdx];
    echo.echoPlaybackIdx += math.max(1, (dt * 30).round());
    if (echo.corruptedEcho && player.alive) {
      final dx = player.x - echo.x;
      final dy = player.y - echo.y;
      final d = math.max(1.0, math.sqrt(dx * dx + dy * dy));
      echo.x += (dx / d) * 190 * dt;
      echo.y += (dy / d) * 190 * dt;
      echo.angleDeg = (math.atan2(dy, dx) * 180 / math.pi) % 360;
      if (f.firing) _fireWeapon(echo);
    } else {
      echo.x = f.x;
      echo.y = f.y;
      echo.angleDeg = f.angleDeg;
      if (f.firing) _fireWeapon(echo);
    }
  }

  void _updateShiftableProps(double dt) {
    final pushables = props.where((p) => p.alive && p.pushable).toList();
    if (pushables.isEmpty) return;

    for (final pr in pushables) {
      final prRad = math.min(pr.w, pr.h) * 0.48;
      for (final a in actors) {
        if (!a.alive || a.isEcho) continue;
        final dx = pr.x - a.x;
        final dy = pr.y - a.y;
        final d = math.sqrt(dx * dx + dy * dy);
        final minD = prRad + a.radius + 3.0;
        if (d > 0.5 && d < minD) {
          final nx = dx / d, ny = dy / d;
          final dot = a.vx * nx + a.vy * ny;
          if (dot > 15.0) {
            final imp = math.min(260.0, dot * 0.85) / math.max(0.4, pr.mass);
            pr.vx += nx * imp * dt * 14.0;
            pr.vy += ny * imp * dt * 14.0;
            pr.angle = (pr.angle + (nx * a.vy - ny * a.vx) * 0.002 * dt) % 360;
          }
        }
      }
    }

    final fixedRects = [
      for (final p in props)
        if (p.alive && p.solid && !p.pushable)
          Rect.fromCenter(center: Offset(p.x, p.y), width: p.w, height: p.h),
    ];

    final drag = math.exp(-7.5 * dt);
    for (final pr in pushables) {
      if (pr.vx.abs() < 1.5 && pr.vy.abs() < 1.5) {
        pr.vx = 0;
        pr.vy = 0;
        continue;
      }
      final rad = math.min(pr.w, pr.h) * 0.45;
      final (nx, ny, hit) = resolveCircle(pr.x + pr.vx * dt, pr.y + pr.vy * dt, rad, fixedRects);
      pr.x = nx;
      pr.y = ny;
      if (hit) {
        pr.vx *= -0.25;
        pr.vy *= -0.25;
      }
      pr.vx *= drag;
      pr.vy *= drag;
    }
  }

  bool _fireWeapon(Actor a) {
    if (!a.alive || a.fireCooldown > 0 || a.reloadTimer > 0) return false;
    final slot = a.currentSlot;
    final spec = slot.spec;
    if (slot.mag <= 0) {
      if (slot.canReload()) a.reloadTimer = spec.reloadTime / a.reloadMult;
      return false;
    }
    slot.mag--;
    final ocRof = a.overclockActive ? 1.38 : 1.0;
    a.fireCooldown = 1.0 / math.max(0.2, spec.fireRate * a.fireRateMult * ocRof);
    a.muzzleFlash = 0.06;

    final baseRad = a.angleDeg * math.pi / 180.0;
    final ocDmg = a.overclockActive ? 1.35 : 1.0;
    for (int i = 0; i < spec.pellets; i++) {
      final sp = ((rng.nextDouble() * 2 - 1) * spec.spreadDeg) * math.pi / 180.0;
      _spawnProjectile(
        a,
        baseRad + sp,
        spec.projSpeed,
        spec.damage * a.damageMult * ocDmg,
        spec.knockback,
        spec.tracerColor,
        spec.projRange,
        spec.explosive,
        spec.blastRadius,
      );
    }
    if (a.isPlayer) addShake(spec.shake);
    if (slot.mag == 0 && slot.canReload()) {
      a.reloadTimer = spec.reloadTime / a.reloadMult;
    }
    return true;
  }

  void _spawnProjectile(
    Actor owner,
    double angleRad,
    double speed,
    double damage,
    double knockback,
    Color color,
    double range,
    bool explosive,
    double blastRadius,
  ) {
    projectiles.add(Projectile(
      x: owner.x + math.cos(angleRad) * (owner.radius + 10),
      y: owner.y + math.sin(angleRad) * (owner.radius + 10),
      vx: math.cos(angleRad) * speed,
      vy: math.sin(angleRad) * speed,
      damage: damage,
      knockback: knockback,
      ownerId: owner.id,
      team: owner.team,
      color: color,
      remainingDist: range,
      explosive: explosive,
      blastRadius: blastRadius,
    ));
  }

  void _performMelee(Actor a) {
    if (!a.alive || a.meleeCooldown > 0) return;
    a.meleeCooldown = 0.42;
    a.meleeSwingTimer = 0.16;
    final rad = a.angleDeg * math.pi / 180.0;
    final fx = math.cos(rad), fy = math.sin(rad);
    for (final other in actors) {
      if (!other.alive || other.id == a.id || other.team == a.team) continue;
      final dx = other.x - a.x, dy = other.y - a.y;
      final d = math.sqrt(dx * dx + dy * dy);
      if (d <= 78 + other.radius && (dx * fx + dy * fy) / math.max(1, d) > 0.2) {
        _damageActor(other, 55 * a.damageMult, a, fx * 280, fy * 280);
        if (a.isPlayer) addShake(5);
      }
    }
  }

  void _throwGrenade(Actor a) {
    if (!a.alive || a.grenades <= 0 || a.grenadeCooldown > 0) return;
    a.grenades--;
    a.grenadeCooldown = 0.85;
    final rad = a.angleDeg * math.pi / 180.0;
    grenades.add(Grenade(
      a.x + math.cos(rad) * 20,
      a.y + math.sin(rad) * 20,
      math.cos(rad) * 420,
      math.sin(rad) * 420,
      a.id,
      a.team,
    ));
  }

  void _explode(double x, double y, double radius, double damage, Actor? owner, int team) {
    addShake(14);
    if (decals.length < 120) decals.add(Decal('scorch', x, y, radius * 0.42, const Color(0xFF28282C)));
    _spawnBurst(x, y, const Color(0xFFFF9A38), 18, 290);
    for (final a in actors) {
      if (!a.alive) continue;
      final dx = a.x - x, dy = a.y - y;
      final d = math.sqrt(dx * dx + dy * dy);
      if (d <= radius + a.radius) {
        final f = math.max(0.25, 1.0 - d / radius);
        final nx = d > 1 ? dx / d : 1.0;
        final ny = d > 1 ? dy / d : 0.0;
        _damageActor(a, damage * f, owner, nx * 360 * f, ny * 360 * f);
      }
    }
    for (final pr in props) {
      if (!pr.alive) continue;
      final dx = pr.x - x, dy = pr.y - y;
      final d = math.sqrt(dx * dx + dy * dy);
      if (d <= radius + 36) {
        if (pr.pushable && d > 1) {
          final imp = 400.0 * (1.0 - d / (radius + 36)) / math.max(0.4, pr.mass);
          pr.vx += (dx / d) * imp;
          pr.vy += (dy / d) * imp;
        }
        if (pr.destructible) _damageProp(pr, damage, owner, team);
      }
    }
  }

  void _damageProp(WorldProp pr, double amt, Actor? attacker, int team) {
    if (!pr.alive || !pr.destructible) return;
    pr.hp -= amt;
    pr.hitFlash = 0.1;
    if (pr.hp <= 0) {
      pr.alive = false;
      pr.solid = false;
      if (pr.kind == 'barrel') {
        _explode(pr.x, pr.y, 150, 125, attacker, team);
      } else {
        _spawnBurst(pr.x, pr.y, const Color(0xFFB98750), 10, 170);
      }
    }
  }

  void _damageActor(Actor victim, double amt, Actor? attacker, double kx, double ky) {
    if (!victim.alive || victim.invulnTimer > 0) return;
    victim.hp -= amt;
    victim.hitFlash = 0.12;
    victim.vx += kx;
    victim.vy += ky;
    if (settings.damageNumbers) {
      floatingNums.add(FloatingNum(
        victim.x + (rng.nextDouble() - 0.5) * 16,
        victim.y - 22,
        amt.round().toString(),
        attacker?.isPlayer == true ? const Color(0xFFFFE15F) : const Color(0xFFFF5F5F),
      ));
    }
    _spawnBurst(victim.x, victim.y, const Color(0xFFDC3737), 4, 140);
    if (victim.hp <= 0) {
      victim.hp = 0;
      victim.alive = false;
      victim.overclockActive = false;
      victim.deaths++;
      victim.respawnTimer = 2.4;
      if (decals.length < 120) decals.add(Decal('blood', victim.x, victim.y, 14, const Color(0xFF7D161C)));
      if (victim.isPlayer && victim.echoHistory.length > 15) {
        _spawnEcho(victim, corrupted: mode == 'endless');
      }
      if (attacker != null && attacker.id != victim.id) {
        attacker.kills++;
        if (attacker.isPlayer) {
          totalKills++;
          totalScore += victim.isBoss ? 500 : (victim.eliteMod != null ? 200 : 100);
          attacker.overclockMeter = (attacker.overclockMeter + (victim.isBoss ? 22 : 12)).clamp(0, 100);
        }
        if (attacker.lifeSteal > 0) attacker.hp = math.min(attacker.maxHp, attacker.hp + attacker.lifeSteal);
      }
      if (!victim.isPlayer && !victim.isEcho && rng.nextDouble() < 0.28) {
        const loot = ['medkit', 'ammo', 'grenade', 'overclock'];
        pickups.add(Pickup(loot[rng.nextInt(loot.length)], victim.x, victim.y));
      }
    }
  }

  void _updateProjectiles(double dt, double enemyDt) {
    final byId = {for (final a in actors) a.id: a};
    for (final p in projectiles) {
      if (!p.alive) continue;
      final pdt = p.team == 0 ? dt : enemyDt;
      p.prevX = p.x;
      p.prevY = p.y;
      p.x += p.vx * pdt;
      p.y += p.vy * pdt;
      p.remainingDist -= math.sqrt(p.vx * p.vx + p.vy * p.vy) * pdt;
      if (p.remainingDist <= 0) {
        p.alive = false;
        continue;
      }
      if (tracers.length < 150) tracers.add(Tracer(p.prevX, p.prevY, p.x, p.y, p.color, p.explosive ? 3 : 2));

      final c = (p.x / kTileSize).floor();
      final r = (p.y / kTileSize).floor();
      if (isOpaqueTile(c, r)) {
        p.alive = false;
        if (p.explosive) _explode(p.x, p.y, p.blastRadius, p.damage, byId[p.ownerId], p.team);
        continue;
      }

      bool hitProp = false;
      for (final pr in props) {
        if (!pr.alive || !pr.solid) continue;
        if ((p.x - pr.x).abs() < pr.w * 0.5 + p.radius && (p.y - pr.y).abs() < pr.h * 0.5 + p.radius) {
          p.alive = false;
          hitProp = true;
          if (p.explosive) {
            _explode(p.x, p.y, p.blastRadius, p.damage, byId[p.ownerId], p.team);
          } else {
            if (pr.pushable) {
              final pm = math.max(1.0, math.sqrt(p.vx * p.vx + p.vy * p.vy));
              final imp = math.min(180.0, p.knockback * 0.65) / math.max(0.4, pr.mass);
              pr.vx += (p.vx / pm) * imp;
              pr.vy += (p.vy / pm) * imp;
            }
            if (pr.destructible) _damageProp(pr, p.damage, byId[p.ownerId], p.team);
          }
          break;
        }
      }
      if (hitProp) continue;

      for (final t in actors) {
        if (!t.alive || t.id == p.ownerId || t.team == p.team) continue;
        if (_dist(t.x, t.y, p.x, p.y) <= t.radius + p.radius) {
          p.alive = false;
          final owner = byId[p.ownerId];
          if (p.explosive) {
            _explode(p.x, p.y, p.blastRadius, p.damage, owner, p.team);
          } else {
            final pm = math.max(1.0, math.sqrt(p.vx * p.vx + p.vy * p.vy));
            _damageActor(t, p.damage, owner, (p.vx / pm) * p.knockback, (p.vy / pm) * p.knockback);
          }
          break;
        }
      }
    }
    projectiles.removeWhere((p) => !p.alive);
  }

  void _updateGrenades(double dt, List<Rect> solidRects) {
    final byId = {for (final a in actors) a.id: a};
    for (final g in grenades) {
      g.fuse -= dt;
      final (nx, ny, hit) = resolveCircle(g.x + g.vx * dt, g.y + g.vy * dt, 7, solidRects);
      if (hit) {
        g.vx *= -0.55;
        g.vy *= -0.55;
      } else {
        g.x = nx;
        g.y = ny;
      }
      final d = math.exp(-2.8 * dt);
      g.vx *= d;
      g.vy *= d;
      if (g.fuse <= 0) {
        g.alive = false;
        _explode(g.x, g.y, 145, 120, byId[g.ownerId], g.team);
      }
    }
    grenades.removeWhere((g) => !g.alive);
  }

  void _updatePickups(double dt) {
    for (final pk in pickups) {
      pk.bob += dt * 4;
      if (player.alive && _dist(player.x, player.y, pk.x, pk.y) < player.radius + 18) {
        if (pk.kind == 'medkit' && player.hp < player.maxHp) {
          player.hp = math.min(player.maxHp, player.hp + pk.value);
          pk.alive = false;
        } else if (pk.kind == 'ammo') {
          for (final s in player.weapons) {
            s.addAmmo(s.spec.magSize * 2);
          }
          pk.alive = false;
        } else if (pk.kind == 'grenade' && player.grenades < player.maxGrenades) {
          player.grenades = math.min(player.maxGrenades, player.grenades + 2);
          pk.alive = false;
        } else if (pk.kind == 'overclock') {
          player.overclockMeter = (player.overclockMeter + pk.value).clamp(0, 100);
          pk.alive = false;
        }
      }
    }
    pickups.removeWhere((p) => !p.alive);
  }

  void _spawnBurst(double x, double y, Color col, int count, double speed) {
    for (int i = 0; i < count; i++) {
      final ang = rng.nextDouble() * math.pi * 2;
      final spd = speed * (0.3 + rng.nextDouble() * 0.7);
      particles.add(Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd, 0.25 + rng.nextDouble() * 0.2, 4, col));
    }
  }

  void _updateEffects(double dt) {
    final drag = math.exp(-4.5 * dt);
    for (final p in particles) {
      p.life -= dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vx *= drag;
      p.vy *= drag;
    }
    particles.removeWhere((p) => p.life <= 0);
    for (final t in tracers) {
      t.life -= dt;
    }
    tracers.removeWhere((t) => t.life <= 0);
    for (final fn in floatingNums) {
      fn.life -= dt;
      fn.y -= 48 * dt;
    }
    floatingNums.removeWhere((fn) => fn.life <= 0);
  }

  void addShake(double mag) {
    if (settings.reducedMotion) return;
    shakeMag = math.min(22.0, shakeMag + mag * settings.screenShake);
  }

  void _updateCamera(double dt) {
    final rad = player.angleDeg * math.pi / 180.0;
    final lead = settings.reducedMotion ? 25.0 : 75.0;
    final tx = player.x + math.cos(rad) * lead;
    final ty = player.y + math.sin(rad) * lead;
    final k = 1.0 - math.exp(-7.5 * dt);
    camX += (tx - camX) * k;
    camY += (ty - camY) * k;
    if (shakeMag > 0.1) {
      final a = rng.nextDouble() * math.pi * 2;
      shakeX = math.cos(a) * shakeMag;
      shakeY = math.sin(a) * shakeMag;
      shakeMag *= math.exp(-14 * dt);
    } else {
      shakeMag = shakeX = shakeY = 0;
    }
  }

  void _updateObjectives(double dt) {
    final hostiles = actors.where((a) => a.alive && a.team == 99 && !a.isEcho).toList();
    if (mode == 'story') {
      if (objective == 'eliminate' || objective == 'escort') {
        if (hostiles.isEmpty) _finish(true, 'SECTOR CLEARED — $levelName');
      } else if (objective == 'hold' && goalZone != null) {
        if (player.alive && _dist(player.x, player.y, goalZone![0], goalZone![1]) <= goalZone![2]) {
          holdProgress += dt;
        }
        if (holdProgress >= holdDuration) _finish(true, 'PERIMETER HELD');
      } else if (goalZone != null) {
        if (player.alive && _dist(player.x, player.y, goalZone![0], goalZone![1]) <= goalZone![2]) {
          _finish(true, 'OBJECTIVE COMPLETE');
        }
      }
    } else if (mode == 'endless') {
      if (!player.alive) {
        _finish(false, 'FALLEN ON WAVE $endlessWave | SEED $seed');
        return;
      }
      if (endlessToSpawn > 0) {
        endlessSpawnTimer -= dt;
        if (endlessSpawnTimer <= 0 && hostiles.length < 22) {
          endlessToSpawn--;
          endlessSpawnTimer = math.max(0.4, 1.3 - endlessWave * 0.05);
          final (sx, sy) = _pickFarSpawn();
          const mods = ['VAMPIRIC', 'JUGGERNAUT', 'HASTE', 'EXPLOSIVE'];
          final isElite = endlessWave >= 2 && rng.nextDouble() < 0.25;
          _spawnBot(
            'endless_${endlessWave}_$frameIndex',
            sx,
            sy,
            99,
            'rusher',
            kWeaponOrder[rng.nextInt(4)],
            ['hitman', 'robot', 'man_brown', 'zombie'][rng.nextInt(4)],
            65 + endlessWave * 10.0,
            eliteMod: isElite ? mods[rng.nextInt(mods.length)] : null,
          );
        }
      } else if (hostiles.isEmpty) {
        totalScore += endlessWave * 250;
        pendingUpgrade = true;
        final copy = List<Map<String, dynamic>>.from(upgradePool)..shuffle(rng);
        upgradeChoices = copy.take(3).toList();
      }
    } else if (mode == 'versus') {
      if (player.kills >= 15) {
        _finish(true, 'VICTORY — ${player.kills} KILLS');
      } else if (elapsed >= 180) {
        _finish(player.kills >= 5, 'TIME UP — ${player.kills} KILLS');
      }
    }
  }

  void _finish(bool won, String msg) {
    if (matchOver) return;
    matchOver = true;
    victory = won;
    resultSummary = msg;
    if (won && mode == 'story') {
      starsEarned = 1 + (elapsed <= parTime ? 1 : 0) + (player.deaths == 0 ? 1 : 0);
    }
  }

  String objectiveText() {
    if (mode == 'endless') {
      final rem = endlessToSpawn + actors.where((a) => a.alive && a.team == 99 && !a.isEcho).length;
      return 'WAVE $endlessWave — $rem LEFT (SEED $seed)';
    }
    if (mode == 'versus') {
      final rem = math.max(0, 180 - elapsed.floor());
      return 'KILLS ${player.kills}/15  |  ${rem ~/ 60}:${(rem % 60).toString().padLeft(2, '0')}';
    }
    if (objective == 'hold') return 'HOLD ZONE: ${holdProgress.toStringAsFixed(1)}s / ${holdDuration.toInt()}s';
    if (objective == 'infiltrate' || objective == 'escape') return 'REACH GREEN EXTRACTION ZONE';
    final rem = actors.where((a) => a.alive && a.team == 99 && !a.isEcho).length;
    return 'ELIMINATE HOSTILES ($rem LEFT)';
  }

  double _dist(double x1, double y1, double x2, double y2) =>
      math.sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1));
}
