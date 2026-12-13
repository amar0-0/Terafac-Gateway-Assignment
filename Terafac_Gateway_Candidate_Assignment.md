# Terafac Engineering Assignment
## Build and Simulate a Robotics Communication Gateway

### Objective

Design a prototype gateway, similar in function to an Anybus product, that lets robots and industrial equipment exchange data across different communication protocols.

Start with **EtherNet/IP ↔ Modbus TCP**, add a **Modbus RTU** extension, and explain how your design could support protocols such as PROFINET, EtherCAT and CANopen later.

### What to build

**1. Interactive 3D model in Three.js**

Show the enclosure, PCB, main components, connectors and wiring. Include rotation, zoom, an internal/exploded view and selectable parts. Selecting a component or connector should reveal its purpose, part number or pinout. Show communication activity and faults using events from the simulation.

**2. Circuit and wiring diagrams**

Provide editable schematics, preferably in KiCad, and clear pin-to-pin wiring diagrams. Include the processor, power supply, communication interfaces, protection, connectors and programming/debug connections. Provide PCB/component placement for the design shown in 3D, and basic power/reset and interface simulations. State any layout or circuit details still to be validated.

**3. Detailed bill of materials (BOM)**

Provide a spreadsheet listing exact part numbers, quantities, component functions, datasheet/supplier links, estimated unit prices, alternatives and total cost. Include the enclosure, connectors and cables. Separate prototype/development costs from the proposed production unit cost, and identify unquoted items.

**4. Software for the selected hardware**

Choose a suitable chip and development board, and explain your choice. Implement the communication bridge, data mapping, configuration and error handling. Provide source code, a reproducible build for the selected target, compiled outputs and flashing instructions. Verify which protocol roles your chosen stacks support.

Clearly label what is **simulated, compiled and tested on hardware**. Target-board testing completes hardware validation; if the board is unavailable, identify those tests as pending.

### Working demonstration

Demonstrate the following using actual protocol stacks and simulated robot/peripheral endpoints:

- Bidirectional EtherNet/IP ↔ Modbus TCP communication, exercising EtherNet/IP **scanner/controller** and **adapter/device** roles in separate setups.
- A job command with an ID and settings, followed by acknowledgement, busy status and completion or fault.
- The same application mapping through a Modbus RTU interface, which may use a virtual serial link.
- Connection loss, stale data and recovery without automatically repeating an old command.

Include logs or packet traces and report the measured communication delay. No physical robot is required.

### Keep everything consistent

The 3D model, circuits, wiring, BOM and software must describe the same design. For example, selecting the RS-485 connector in the viewer should let us trace its pins to the circuit, identify the corresponding parts in the BOM and find the matching firmware configuration.

### What to submit

Submit a repository or ZIP containing the 3D application, editable hardware files and readable diagram exports, BOM, software and build outputs, simulation/test files, and setup/build/run/flash instructions. Include a short demo walkthrough and a brief explanation of your design choices, test results, dependencies, limitations and remaining work.

You may use existing libraries, protocol stacks and reference designs. Identify what you reused and explain your implementation and integration decisions.

### How we will evaluate

We will assess **engineering judgment, functional correctness, consistency across hardware and software, testing quality, and ease of reproducing your work**.

Your submission should let another engineer inspect the product, understand its wiring and cost, build its software and reproduce the communication demo.
